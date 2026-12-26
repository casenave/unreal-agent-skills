"""Minimal phased DAG runner with journaling, scope snapshots and bounded resume.

This is not a general adaptive scheduler: it dispatches ready tasks in sorted
order, supports phase barriers and parallel groups launched by run_group, records
JSONL journal entries and fails closed unless a task declares explicit read-only
semantics or write scopes and an external reconciliation proof is supplied for
any retry after interruption/failure.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

from . import core

REPO_ROOT = str(Path(__file__).resolve().parents[2])


def _load_state(path: str, dag: dict[str, Any]) -> dict[str, Any]:
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as handle:
            state = json.load(handle)
        if isinstance(state, dict) and isinstance(state.get("statuses"), dict):
            state.setdefault("retries", {})
            state.setdefault("snapshots", {})
            state.setdefault("events", [])
            state.setdefault("sessions", {})
            state.setdefault("agent_states", {})
            state.setdefault("agent_snapshots", {})
            return state
    return {"statuses": {n: str(t.get("status", "pending")).lower() for n, t in dag["tasks"].items()},
            "retries": {}, "snapshots": {}, "events": [], "sessions": {}, "agent_states": {},
            "agent_snapshots": {}, "run_started_epoch": time.time()}


def _journal(path: str, event: dict[str, Any]) -> None:
    core.append_jsonl(path, event)


def _abs_root(root: str) -> str:
    return os.path.abspath(root)


def _expand_command(command: list[str], root: str, config: str | None) -> list[str]:
    out = []
    for part in command:
        text = str(part)
        text = text.replace("{root}", root).replace("{python}", sys.executable)
        text = text.replace("{config}", os.path.abspath(config) if config else "")
        text = text.replace("{repo}", REPO_ROOT)
        out.append(text)
    return out


def _child_env(root: str) -> dict[str, str]:
    env = dict(os.environ)
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = REPO_ROOT + (os.pathsep + existing if existing else "")
    env["C09_DAG_CWD"] = root
    return env


def _invoke_command(command_runner, cmd: list[str], root: str, timeout_s: float | None):
    kwargs: dict[str, Any] = {"cwd": root, "capture_output": True, "text": True}
    if timeout_s is not None:
        kwargs["timeout"] = timeout_s
    if command_runner is subprocess.run:
        kwargs["env"] = _child_env(root)
    return command_runner(cmd, **kwargs)


def _expand_path(value: str, root: str, config: str | None = None) -> str:
    return (str(value).replace("{root}", root)
            .replace("{config}", os.path.abspath(config) if config else "")
            .replace("{repo}", REPO_ROOT))


def _task_specs(root: str, task: dict[str, Any], config: str | None) -> list[dict[str, Any]]:
    specs_template = task.get("specs_path")
    if not specs_template:
        return []
    path = _expand_path(specs_template, root, config)
    try:
        with open(path, "r", encoding="utf-8") as handle:
            specs = json.load(handle)
        return specs if isinstance(specs, list) else []
    except Exception:
        return []


def _merge_session_row(existing: dict[str, Any] | None, incoming: dict[str, Any]) -> dict[str, Any]:
    row = dict(existing or {})
    sid = incoming.get("session_id")
    prior_ids = list(row.get("session_ids") or [])
    if sid and sid not in prior_ids:
        prior_ids.append(sid)
    costs = dict(row.get("cost_by_session") or {})
    inc_cost = incoming.get("cost")
    if sid and inc_cost is not None:
        try:
            costs[sid] = max(float(costs.get(sid, 0.0)), float(inc_cost))
        except (TypeError, ValueError):
            pass
    total = round(sum(float(v) for v in costs.values()), 8) if costs else row.get("cost")
    # Never drop a previously known cost when a continuation lacks cost.
    if inc_cost is None and row.get("cost") is not None and not costs:
        total = row["cost"]
    for key in ("agent", "workdir", "result_path", "status", "utc_started", "utc_ended", "manifest", "reconciliation_required"):
        if incoming.get(key) is not None:
            row[key] = incoming[key]
    row["session_id"] = sid or row.get("session_id")
    row["session_ids"] = prior_ids
    row["cost_by_session"] = costs
    row["cost"] = total
    row["cost_missing"] = total is None or any(s not in costs for s in prior_ids)
    return row


def _ingest_sessions(state: dict[str, Any], root: str, task_name: str, task: dict[str, Any],
                     config: str | None) -> dict[str, Any]:
    sessions_dir = os.path.join(root, "sessions")
    spec_agents = [sp.get("agent") for sp in _task_specs(root, task, config) if isinstance(sp, dict) and sp.get("agent")]
    if not spec_agents and isinstance(task.get("agents"), dict):
        spec_agents = list(task["agents"].keys())
    task_sessions = state.setdefault("sessions", {}).setdefault(task_name, {})
    for agent in spec_agents:
        if not isinstance(agent, str):
            continue
        incoming: dict[str, Any] = {}
        for suffix in (".session.json", ".result.json"):
            path = os.path.join(sessions_dir, agent + suffix)
            if os.path.isfile(path):
                try:
                    with open(path, "r", encoding="utf-8") as handle:
                        doc = json.load(handle)
                    if isinstance(doc, dict):
                        incoming.update({k: v for k, v in doc.items() if v is not None})
                except Exception:
                    continue
        if incoming:
            incoming.setdefault("agent", agent)
            merged = _merge_session_row(task_sessions.get(agent), incoming)
            task_sessions[agent] = merged
            state["agent_states"].setdefault(task_name, {})
            old = state["agent_states"][task_name].get(agent) or {}
            state["agent_states"][task_name][agent] = {
                **old, "session_id": merged.get("session_id"),
                "session_ids": merged.get("session_ids"), "cost": merged.get("cost"),
                "status": merged.get("status") or old.get("status"),
                "reconciliation_required": merged.get("reconciliation_required", old.get("reconciliation_required", False)),
            }
    return task_sessions


def _snapshot_scopes(task: dict[str, Any], project_content: str | None) -> dict[str, dict[str, str]]:
    scopes = core.task_write_scopes(task)
    if not scopes:
        return {}
    if not project_content:
        raise core.SnapshotError("project_content_missing_for_write_task")
    return {scope: core.scan_scope_files(project_content, scope) for scope in scopes}


def _snapshot_agents(task: dict[str, Any], project_content: str | None) -> dict[str, dict[str, dict[str, str]]]:
    out: dict[str, dict[str, dict[str, str]]] = {}
    agents = task.get("agents")
    if not isinstance(agents, dict):
        return out
    for agent, spec in agents.items():
        if not isinstance(spec, dict):
            continue
        try:
            out[agent] = _snapshot_scopes(spec, project_content)
        except Exception:
            out[agent] = {}
            raise
    return out


def _mutation_for_scopes(scopes: list[str], snapshots: Any, project_content: str | None) -> tuple[bool, str | None]:
    if not scopes:
        return False, None
    if not project_content:
        return True, "project_content_missing"
    if not isinstance(snapshots, dict):
        return True, "snapshot_missing"
    for scope in scopes:
        if scope not in snapshots or not isinstance(snapshots[scope], dict):
            return True, "snapshot_missing"
        try:
            if core.scope_mutated(project_content, scope, snapshots[scope]):
                return True, "scope_mutated"
        except Exception as exc:
            return True, f"snapshot_error:{type(exc).__name__}"
    return False, None


def _proof_path(root: str, task_name: str, task: dict[str, Any], config: str | None,
                agent: str | None = None) -> str:
    template = task.get("reconciliation_proof_path")
    if agent:
        template = task.get("agent_reconciliation_proof_path") or (template if template and "{agent}" in template else None)
        if template:
            return _expand_path(template, root, config).replace("{agent}", agent)
        return os.path.join(root, "results", "reconciliation", f"{task_name}__{agent}.json")
    if template:
        return _expand_path(template, root, config)
    return os.path.join(root, "results", "reconciliation", f"{task_name}.json")


def _load_proof(root: str, task_name: str, task: dict[str, Any], config: str | None,
                agent: str | None = None, *, state: dict[str, Any]) -> dict[str, Any] | None:
    path = _proof_path(root, task_name, task, config, agent)
    incident = state.get("incidents", {}).get(task_name)
    if not isinstance(incident, dict) or not incident.get("id") or not isinstance(incident.get("started_epoch"), (int, float)):
        return None  # Legacy or missing incident: never treat old proof as sufficient.
    expected = {"incident_id": incident["id"], "task": task_name}
    if agent is not None:
        expected["agent"] = agent
        session = state.get("sessions", {}).get(task_name, {}).get(agent, {})
        expected["session_id"] = session.get("session_id")
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as handle:
            doc = json.load(handle)
        check = core.validate_reconciliation_proof(doc, expected=expected,
                                                   not_before_epoch=incident["started_epoch"])
        return doc if check["ok"] else {"_invalid_incident_proof": check["errors"]}
    except Exception:
        return {"_unreadable": True}


def _reconcile_running(state: dict[str, Any], dag: dict[str, Any], project_content: str | None,
                       journal_path: str, root: str, config: str | None) -> None:
    """Reconcile interrupted running tasks with per-agent granularity.

    Interrupted group tasks are never blindly relaunched as a whole; each agent
    is classified separately and the parent requires explicit reconciliation.
    """
    for name, status in list(state["statuses"].items()):
        task = (dag.get("tasks") or {}).get(name) or {}
        is_group = isinstance(task.get("agents"), dict) or bool(task.get("specs_path"))
        if str(status).lower() != "running" and not (
                str(status).lower() == "reconciliation_required" and not is_group
                and name in state.get("incidents", {})):
            continue
        _ingest_sessions(state, root, name, task, config)
        if is_group:
            agents = task.get("agents") if isinstance(task.get("agents"), dict) else {}
            agent_names = list(agents.keys()) or list(state.get("sessions", {}).get(name, {}).keys())
            task_agent_states = state.setdefault("agent_states", {}).setdefault(name, {})
            for agent in agent_names:
                spec = agents.get(agent) if isinstance(agents.get(agent), dict) else {}
                try:
                    scopes = core.task_write_scopes(spec) if spec else []
                except core.ConfigError as exc:
                    scopes = []
                    mutation_reason = f"unknown_write_scope:{exc}"
                else:
                    mutation_reason = None
                snapshots = ((state.get("agent_snapshots") or {}).get(name) or {}).get(agent)
                if mutation_reason is None:
                    mutated, mutation_reason = _mutation_for_scopes(scopes, snapshots, project_content)
                else:
                    mutated = True
                proof = _load_proof(root, name, task, config, agent, state=state)
                proof_check = core.validate_reconciliation_proof(proof)
                prev = task_agent_states.get(agent) or {}
                if mutated or not proof_check["ok"]:
                    agent_status = "reconciliation_required"
                else:
                    agent_status = "resume_eligible_individual_only"
                task_agent_states[agent] = {
                    **prev, "status": agent_status, "mutation_reason": mutation_reason,
                    "proof_ok": proof_check["ok"], "reconciliation_required": True,
                    "session_id": (prev.get("session_id") or state["sessions"].get(name, {}).get(agent, {}).get("session_id")),
                }
                _journal(journal_path, {"event": "agent_interrupted_reconciled", "task": name,
                                        "agent": agent, "utc": core.utc_now(),
                                        "status": agent_status, "reason": mutation_reason,
                                        "proof_ok": proof_check["ok"]})
            state["statuses"][name] = "reconciliation_required"
            _journal(journal_path, {"event": "task_interrupted_reconciliation_required", "task": name,
                                    "utc": core.utc_now(), "reason": "group_interrupted_reconcile_per_agent",
                                    "agents": task_agent_states})
            continue
        try:
            scopes = core.task_write_scopes(task)
        except core.ConfigError as exc:
            state["statuses"][name] = "reconciliation_required"
            _journal(journal_path, {"event": "task_interrupted_reconciliation_required", "task": name,
                                    "utc": core.utc_now(), "reason": f"unknown_write_scope:{exc}"})
            continue
        snapshots = (state.get("snapshots") or {}).get(name)
        mutated, mutation_reason = _mutation_for_scopes(scopes, snapshots, project_content)
        proof = _load_proof(root, name, task, config, state=state)
        plan = core.plan_resume(dag, name, "timeout_interrupted",
                                mutated_scopes=scopes if mutated else [],
                                observed=state["statuses"],
                                retries_used=int((state.get("retries") or {}).get(name, 0)),
                                external_reconciliation=proof)
        if mutated:
            state["statuses"][name] = "reconciliation_required"
            _journal(journal_path, {"event": "task_interrupted_reconciliation_required", "task": name,
                                    "utc": core.utc_now(), "reason": mutation_reason, "scopes": scopes})
        elif plan["allowed"]:
            state["retries"][name] = int((state.get("retries") or {}).get(name, 0)) + 1
            state["statuses"][name] = "ready"
            _journal(journal_path, {"event": "task_interrupted_retry", "task": name,
                                    "utc": core.utc_now(), "reason": plan["reason"]})
        elif plan["reason"] in ("external_reconciliation_proof_required", "external_reconciliation_proof_invalid"):
            state["statuses"][name] = "reconciliation_required"
            _journal(journal_path, {"event": "task_interrupted_reconciliation_required", "task": name,
                                    "utc": core.utc_now(), "reason": plan["reason"],
                                    "proof_errors": plan.get("proof_errors")})
        else:
            state["statuses"][name] = "failed"
            _journal(journal_path, {"event": "task_interrupted_failed", "task": name,
                                    "utc": core.utc_now(), "reason": plan["reason"]})


def _expected_manifest_config(task: dict[str, Any], path: str, root: str, config: str | None) -> dict[str, Any]:
    expected = task.get("expected_manifests") or {}
    if isinstance(expected, dict):
        for key, val in expected.items():
            if _expand_path(str(key), root, config) == path:
                return val if isinstance(val, dict) else {}
    return {}


def _validate_declarative_manifests(task: dict[str, Any], paths: list[str], root: str, config: str | None,
                                    state: dict[str, Any]) -> list[dict[str, Any]]:
    invalid: list[dict[str, Any]] = []
    required_keys = task.get("manifest_required_keys") or task.get("required_result_keys")
    strict = bool(task.get("expected_manifests") or required_keys or task.get("external_validation_paths"))
    for p in paths:
        if not p.lower().endswith(".json"):
            continue
        exp = _expected_manifest_config(task, p, root, config)
        if not strict and not exp:
            check = core.validate_result_manifest(p, required_keys or [])
            if not check["ok"]:
                invalid.append({"path": p, "errors": [check.get("error") or "invalid"], **check})
            continue
        expected_session = exp.get("expected_session_id")
        if not expected_session:
            agent = exp.get("expected_task") or exp.get("agent") or os.path.basename(os.path.dirname(p))
            for suffix in (".result.json", ".session.json"):
                sp = os.path.join(root, "sessions", str(agent) + suffix)
                if os.path.isfile(sp):
                    try:
                        with open(sp, "r", encoding="utf-8") as handle:
                            doc = json.load(handle)
                        if isinstance(doc, dict) and doc.get("session_id"):
                            expected_session = doc["session_id"]
                            break
                    except Exception:
                        pass
        ext_tpl = exp.get("external_validation_path") or task.get("external_validation_path")
        ext_path = _expand_path(ext_tpl, root, config) if ext_tpl else None
        if ext_path and os.path.isfile(ext_path):
            # Report is shared; optional per-path asset map stays in the report.
            ext = ext_path
        else:
            ext = None
        require_ext = exp.get("require_external_validation", task.get("require_external_validation", True))
        stale_before = exp.get("stale_before_epoch")
        if stale_before is None and task.get("stale_manifest_before_run", True):
            stale_before = state.get("run_started_epoch")
        check = core.validate_agent_manifest(
            p, required_keys=required_keys or core.REQUIRED_MANIFEST_KEYS,
            expected_run_id=exp.get("expected_run_id") or task.get("expected_run_id"),
            expected_task=exp.get("expected_task") or exp.get("agent") or task.get("expected_task"),
            expected_session_id=expected_session,
            expected_assets=exp.get("expected_assets"),
            expected_scopes=exp.get("expected_scopes"),
            allow_partial=bool(exp.get("allow_partial") or task.get("allow_partial_waiver")),
            stale_before=stale_before,
            external_validation=ext,
            require_external_validation=bool(require_ext),
        )
        if not check["ok"]:
            invalid.append({"path": p, **check})
    return invalid


def run_dag(dag_path: str, *, root: str | None = None, config_path: str | None = None,
            dry_run: bool = False, command_runner=subprocess.run,
            env: dict[str, str] | None = None) -> dict[str, Any]:
    abs_dag = os.path.abspath(dag_path)
    with open(abs_dag, encoding="utf-8") as handle:
        raw_dag = json.load(handle)
    dag = core.expand_vars(raw_dag, os.environ if env is None else env)
    validation = core.validate_dag(dag)
    if not validation["ok"]:
        return {"ok": False, "errors": validation["errors"]}
    base_dir = os.path.dirname(abs_dag)
    root = _abs_root(root or dag.get("root") or base_dir)
    if config_path:
        config_path = os.path.abspath(config_path)
    state_path = os.path.join(root, dag.get("state", "results/dag_state.json"))
    journal_path = os.path.join(root, dag.get("journal", "results/journal.jsonl"))
    state = _load_state(state_path, dag)
    state.setdefault("run_started_epoch", time.time())
    dag_order = core.topological_order(dag)
    if dry_run:
        return {"ok": True, "order": dag_order, "ready": core.ready_tasks(dag, state["statuses"]),
                "statuses": state["statuses"], "root": root, "config": config_path}
    project_content = None
    if config_path:
        cfg = core.load_config(config_path, env=os.environ if env is None else env)
        project_content = cfg.get("project_content") or (cfg.get("ue") or {}).get("project_content")
        if project_content and not os.path.isabs(project_content):
            project_content = os.path.abspath(os.path.join(os.path.dirname(config_path), project_content))
    _reconcile_running(state, dag, project_content, journal_path, root, config_path)
    core.atomic_write_json(state_path, state)
    while True:
        ready = core.ready_tasks(dag, state["statuses"])
        if not ready:
            break
        progressed = False
        for name in ready:
            task = dag["tasks"][name]
            status = state["statuses"].get(name, "pending")
            if status in core.DONE_STATUSES:
                continue
            command = task.get("command")
            if not command:
                paths = [_expand_path(p, root, config_path) for p in task.get("result_paths", [])]
                missing = [p for p in paths if not os.path.isfile(p)]
                invalid = [] if missing else _validate_declarative_manifests(task, paths, root, config_path, state)
                if missing or invalid:
                    state["statuses"][name] = "blocked"
                    _journal(journal_path, {"event": "task_blocked", "task": name, "utc": core.utc_now(),
                                            "missing": missing, "invalid": invalid})
                    core.atomic_write_json(state_path, state)
                    progressed = True
                    continue
                state["statuses"][name] = "done"
                _journal(journal_path, {"event": "task_done", "task": name, "utc": core.utc_now(), "declarative": True})
                core.atomic_write_json(state_path, state)
                progressed = True
                continue
            is_group = isinstance(task.get("agents"), dict) or bool(task.get("specs_path"))
            try:
                before = _snapshot_scopes(task, project_content)
                agent_before = _snapshot_agents(task, project_content) if is_group else {}
            except Exception as exc:
                state["statuses"][name] = "reconciliation_required"
                _journal(journal_path, {"event": "task_snapshot_failed", "task": name,
                                        "utc": core.utc_now(), "error": f"{type(exc).__name__}: {exc}"})
                core.atomic_write_json(state_path, state)
                progressed = True
                break
            state["snapshots"][name] = before
            if is_group:
                state.setdefault("agent_snapshots", {}).setdefault(name, {}).update(agent_before)
                _ingest_sessions(state, root, name, task, config_path)
            state["statuses"][name] = "running"
            start_utc = core.utc_now(); t0 = time.time()
            incident = {"id": uuid.uuid4().hex, "started_epoch": t0}
            state.setdefault("incidents", {})[name] = incident
            _journal(journal_path, {"event": "task_start", "task": name, "utc": start_utc,
                                    "incident_id": incident["id"],
                                    "attempt": int(state["retries"].get(name, 0)) + 1,
                                    "scopes": sorted(before)})
            core.atomic_write_json(state_path, state)
            cmd = _expand_command(command, root, config_path)
            timeout_s = task.get("timeout_s", (dag.get("limits") or {}).get("command_timeout_s"))
            timed_out = False
            exec_error = None
            stdout = ""; stderr = ""; returncode = None
            try:
                proc = _invoke_command(command_runner, cmd, root, timeout_s)
                returncode = proc.returncode
                stdout = proc.stdout or ""; stderr = proc.stderr or ""
            except subprocess.TimeoutExpired as exc:
                timed_out = True
                stdout = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
                stderr = (exc.stderr or "") if isinstance(exc.stderr, str) else ""
            except Exception as exc:
                exec_error = type(exc).__name__
                stderr = str(exc)[:500]
            duration = round(time.time() - t0, 3)
            if is_group:
                _ingest_sessions(state, root, name, task, config_path)
            ok = (not timed_out and exec_error is None and returncode == 0)
            if ok:
                missing = [_expand_path(p, root, config_path) for p in task.get("result_paths", [])
                           if not os.path.isfile(_expand_path(p, root, config_path))]
                if missing:
                    ok = False
            end_utc = core.utc_now()
            state["events"].append({"task": name, "start": start_utc, "end": end_utc,
                                    "duration_s": duration, "ok": ok, "timed_out": timed_out})
            _journal(journal_path, {"event": "task_timeout" if timed_out else "task_end", "task": name,
                                    "utc": end_utc, "duration_s": duration, "returncode": returncode, "ok": ok,
                                    "timed_out": timed_out, "error": exec_error})
            if ok:
                state["statuses"][name] = "done"
                _journal(journal_path, {"event": "task_done", "task": name, "utc": end_utc})
                core.atomic_write_json(state_path, state)
                progressed = True
                continue
            try:
                scopes = core.task_write_scopes(task)
            except core.ConfigError as exc:
                state["statuses"][name] = "reconciliation_required"
                _journal(journal_path, {"event": "task_reconciliation_required", "task": name,
                                        "utc": core.utc_now(), "reason": f"unknown_write_scope:{exc}"})
                core.atomic_write_json(state_path, state)
                progressed = True
                break
            mutated, mutation_reason = _mutation_for_scopes(scopes, before, project_content)
            if is_group:
                agents_map = task.get("agents") if isinstance(task.get("agents"), dict) else {}
                agent_names = list(agents_map.keys()) or list(state.get("sessions", {}).get(name, {}).keys())
                for agent in agent_names:
                    spec = agents_map.get(agent) if isinstance(agents_map.get(agent), dict) else {}
                    try:
                        ascopes = core.task_write_scopes(spec) if spec else []
                    except core.ConfigError:
                        ascopes = []
                    asnap = ((state.get("agent_snapshots") or {}).get(name) or {}).get(agent)
                    amut, areason = _mutation_for_scopes(ascopes, asnap, project_content)
                    proof = _load_proof(root, name, task, config_path, agent, state=state)
                    proof_ok = core.validate_reconciliation_proof(proof)["ok"]
                    astate = state.setdefault("agent_states", {}).setdefault(name, {}).setdefault(agent, {})
                    astate.update({"mutation_reason": areason, "proof_ok": proof_ok,
                                   "reconciliation_required": True,
                                   "status": "resume_eligible_individual_only" if (proof_ok and not amut) else "reconciliation_required",
                                   "session_id": astate.get("session_id") or state.get("sessions", {}).get(name, {}).get(agent, {}).get("session_id")})
                    _journal(journal_path, {"event": "agent_failed_reconciled", "task": name, "agent": agent,
                                            "utc": core.utc_now(), "mutated": amut, "reason": areason,
                                            "proof_ok": proof_ok, "status": astate["status"]})
                state["statuses"][name] = "reconciliation_required"
                _journal(journal_path, {"event": "task_reconciliation_required", "task": name,
                                        "utc": core.utc_now(), "reason": "group_task_never_relaunched_blindly",
                                        "timed_out": timed_out, "returncode": returncode})
                core.atomic_write_json(state_path, state)
                progressed = True
                break
            proof = _load_proof(root, name, task, config_path, state=state)
            failed_status = "timeout_interrupted" if timed_out else "failed"
            plan = core.plan_resume(dag, name, failed_status,
                                    mutated_scopes=scopes if mutated else [],
                                    observed=state["statuses"],
                                    retries_used=int(state["retries"].get(name, 0)),
                                    external_reconciliation=proof)
            if mutated:
                state["statuses"][name] = "reconciliation_required"
                _journal(journal_path, {"event": "task_reconciliation_required", "task": name,
                                        "utc": core.utc_now(), "reason": mutation_reason or plan["reason"]})
            elif plan["allowed"]:
                state["retries"][name] = int(state["retries"].get(name, 0)) + 1
                state["statuses"][name] = "ready"
                _journal(journal_path, {"event": "task_retry", "task": name, "utc": core.utc_now(),
                                        "reason": plan["reason"], "retry": state["retries"][name]})
            elif plan["reason"] in ("external_reconciliation_proof_required", "external_reconciliation_proof_invalid"):
                state["statuses"][name] = "reconciliation_required"
                _journal(journal_path, {"event": "task_reconciliation_required", "task": name,
                                        "utc": core.utc_now(), "reason": plan["reason"],
                                        "proof_errors": plan.get("proof_errors")})
            else:
                state["statuses"][name] = "failed"
                _journal(journal_path, {"event": "task_failed", "task": name, "utc": core.utc_now(),
                                        "reason": plan["reason"], "stdout_head": stdout[:500],
                                        "stderr_head": stderr[:500]})
            progressed = True
            core.atomic_write_json(state_path, state)
            break
        core.atomic_write_json(state_path, state)
        if not progressed:
            break
    ok = all(state["statuses"].get(n) in core.DONE_STATUSES for n in dag["tasks"])
    result = {"ok": ok, "statuses": state["statuses"], "retries": state["retries"],
              "sessions": state.get("sessions", {}), "agent_states": state.get("agent_states", {}),
              "state_path": state_path, "journal": journal_path}
    core.atomic_write_json(state_path, state)
    _journal(journal_path, {"event": "dag_end", "utc": core.utc_now(), "ok": ok, "statuses": state["statuses"]})
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="C09 phased DAG runner")
    parser.add_argument("--dag", required=True); parser.add_argument("--root"); parser.add_argument("--config")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    result = run_dag(args.dag, root=args.root, config_path=args.config, dry_run=args.dry_run)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
