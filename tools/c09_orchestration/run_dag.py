"""Minimal adaptive DAG runner with journaling, scope snapshots and bounded resume.

Commands are explicit task data (no hidden framework): a task may declare
``command`` (list; ``{root}``, ``{python}``, ``{config}`` placeholders), optional
``write_scope`` and ``result_paths``. The runner dispatches ready tasks in order,
records JSONL journal entries, retries only failed tasks whose write scope was
not mutated, and stops for explicit reconciliation otherwise.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from typing import Any

from . import core


def _load_state(path: str, dag: dict[str, Any]) -> dict[str, Any]:
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as handle:
            state = json.load(handle)
        if isinstance(state, dict) and isinstance(state.get("statuses"), dict):
            return state
    return {"statuses": {n: str(t.get("status", "pending")).lower() for n, t in dag["tasks"].items()},
            "retries": {}, "snapshots": {}, "events": []}


def _journal(path: str, event: dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False) + "\n")


def _expand_command(command: list[str], root: str, config: str | None) -> list[str]:
    out = []
    for part in command:
        out.append(str(part).replace("{root}", root).replace("{python}", sys.executable).replace("{config}", config or ""))
    return out


def _invoke_command(command_runner, cmd: list[str], root: str, timeout_s: float | None):
    if timeout_s is None:
        return command_runner(cmd, cwd=root, capture_output=True, text=True)
    return command_runner(cmd, cwd=root, capture_output=True, text=True, timeout=timeout_s)


def _reconcile_running(state: dict[str, Any], dag: dict[str, Any], project_content: str | None, journal_path: str) -> None:
    """Reconcile tasks left in ``running`` state by a previous killed/interrupted run."""
    for name, status in list(state["statuses"].items()):
        if str(status).lower() != "running":
            continue
        task = (dag.get("tasks") or {}).get(name) or {}
        scope = task.get("write_scope")
        before = (state.get("snapshots") or {}).get(name)
        mutated = True
        if not scope:
            mutated = False
        elif isinstance(before, dict) and project_content:
            try:
                mutated = core.scope_mutated(project_content, scope, before)
            except Exception:
                mutated = True
        plan = core.plan_resume(dag, name, "timeout_interrupted",
                                mutated_scopes=[scope] if (scope and mutated) else [],
                                observed=state["statuses"],
                                retries_used=int((state.get("retries") or {}).get(name, 0)))
        if mutated:
            state["statuses"][name] = "reconciliation_required"
            _journal(journal_path, {"event": "task_interrupted_reconciliation_required", "task": name, "utc": core.utc_now(), "scope": scope})
        elif plan["allowed"]:
            state["retries"][name] = int((state.get("retries") or {}).get(name, 0)) + 1
            state["statuses"][name] = "ready"
            _journal(journal_path, {"event": "task_interrupted_retry", "task": name, "utc": core.utc_now(), "reason": plan["reason"]})
        else:
            state["statuses"][name] = "failed"
            _journal(journal_path, {"event": "task_interrupted_failed", "task": name, "utc": core.utc_now(), "reason": plan["reason"]})


def run_dag(dag_path: str, *, root: str | None = None, config_path: str | None = None,
            dry_run: bool = False, command_runner=subprocess.run) -> dict[str, Any]:
    with open(dag_path, encoding="utf-8") as handle:
        dag = json.load(handle)
    validation = core.validate_dag(dag)
    if not validation["ok"]:
        return {"ok": False, "errors": validation["errors"]}
    root = root or dag.get("root") or "."
    state_path = os.path.join(root, dag.get("state", "results/dag_state.json"))
    journal_path = os.path.join(root, dag.get("journal", "results/journal.jsonl"))
    state = _load_state(state_path, dag)
    dag_order = core.topological_order(dag)
    if dry_run:
        return {"ok": True, "order": dag_order, "ready": core.ready_tasks(dag, state["statuses"]), "statuses": state["statuses"]}
    project_content = None
    if config_path:
        cfg = core.load_config(config_path, env=os.environ)
        project_content = cfg.get("project_content") or (cfg.get("ue") or {}).get("project_content")
    state.setdefault("snapshots", {})
    state.setdefault("retries", {})
    _reconcile_running(state, dag, project_content, journal_path)
    core.atomic_write_json(state_path, state)
    retry_limit = int((dag.get("limits") or {}).get("max_retries_failed_no_mutation", 1))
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
                # Declarative barrier/checkpoint task (preflight or manifest_barrier).
                paths = [p.replace("{root}", root) for p in task.get("result_paths", [])]
                missing = [p for p in paths if not os.path.isfile(p)]
                invalid: list[dict[str, Any]] = []
                required_keys = task.get("manifest_required_keys") or task.get("required_result_keys")
                if required_keys and not missing:
                    for p in paths:
                        if str(p).lower().endswith(".json"):
                            check = core.validate_result_manifest(p, required_keys)
                            if not check["ok"]:
                                invalid.append({"path": p, "missing": check.get("missing"), "error": check.get("error")})
                if missing or invalid:
                    state["statuses"][name] = "blocked"
                    _journal(journal_path, {"event": "task_blocked", "task": name, "utc": core.utc_now(),
                                            "missing": missing, "invalid": invalid})
                    progressed = True
                    continue
                state["statuses"][name] = "done"
                _journal(journal_path, {"event": "task_done", "task": name, "utc": core.utc_now(), "declarative": True})
                progressed = True
                continue
            scope = task.get("write_scope")
            before = core.scan_scope_files(project_content, scope) if (scope and project_content) else {}
            state["snapshots"][name] = before
            state["statuses"][name] = "running"
            start_utc = core.utc_now(); t0 = time.time()
            _journal(journal_path, {"event": "task_start", "task": name, "utc": start_utc, "attempt": int(state["retries"].get(name, 0)) + 1})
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
            ok = (not timed_out and exec_error is None and returncode == 0)
            if ok:
                missing = [p for p in task.get("result_paths", []) if not os.path.isfile(p.replace("{root}", root))]
                if missing:
                    ok = False
            end_utc = core.utc_now()
            state["events"].append({"task": name, "start": start_utc, "end": end_utc, "duration_s": duration, "ok": ok, "timed_out": timed_out})
            _journal(journal_path, {"event": "task_timeout" if timed_out else "task_end", "task": name, "utc": end_utc,
                                    "duration_s": duration, "returncode": returncode, "ok": ok,
                                    "timed_out": timed_out, "error": exec_error})
            if ok:
                state["statuses"][name] = "done"
                progressed = True
                core.atomic_write_json(state_path, state)
                continue
            mutated = bool(scope and project_content and core.scope_mutated(project_content, scope, before))
            failed_status = "timeout_interrupted" if timed_out else "failed"
            plan = core.plan_resume(dag, name, failed_status, mutated_scopes=[scope] if mutated else [],
                                    observed=state["statuses"], retries_used=int(state["retries"].get(name, 0)))
            if plan["allowed"]:
                state["retries"][name] = int(state["retries"].get(name, 0)) + 1
                state["statuses"][name] = "ready"
                _journal(journal_path, {"event": "task_retry", "task": name, "utc": core.utc_now(), "reason": plan["reason"], "retry": state["retries"][name]})
            elif mutated:
                state["statuses"][name] = "reconciliation_required"
                _journal(journal_path, {"event": "task_reconciliation_required", "task": name, "utc": core.utc_now(), "reason": plan["reason"]})
            else:
                state["statuses"][name] = "failed"
                _journal(journal_path, {"event": "task_failed", "task": name, "utc": core.utc_now(), "reason": plan["reason"], "stdout_head": stdout[:500], "stderr_head": stderr[:500]})
            progressed = True
            core.atomic_write_json(state_path, state)
            break  # re-evaluate readiness after a failure/retry
        core.atomic_write_json(state_path, state)
        if not progressed:
            break
    ok = all(state["statuses"].get(n) in core.DONE_STATUSES for n in dag["tasks"])
    result = {"ok": ok, "statuses": state["statuses"], "retries": state["retries"], "state_path": state_path, "journal": journal_path}
    core.atomic_write_json(state_path, state)
    _journal(journal_path, {"event": "dag_end", "utc": core.utc_now(), "ok": ok, "statuses": state["statuses"]})
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="C09 minimal adaptive DAG runner")
    parser.add_argument("--dag", required=True); parser.add_argument("--root"); parser.add_argument("--config")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    result = run_dag(args.dag, root=args.root, config_path=args.config, dry_run=args.dry_run)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
