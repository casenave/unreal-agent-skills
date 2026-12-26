"""Portable OpenCode session-group runner (no embedded credentials or paths).

Adapted from the C07/C08 advance launcher. Reads credentials and endpoints from
environment variables declared in the config; never logs secrets. The budget is
an indicative pre-dispatch checkpoint, not a hard cap.
"""
from __future__ import annotations

import base64
import concurrent.futures
import json
import math
import os
import uuid
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from . import core

TERMINAL_SUCCESS = {"success", "succeeded", "completed", "complete", "ok", "done", "passed"}


class GroupHttpError(RuntimeError):
    def __init__(self, status: int, body: str):
        super().__init__(f"HTTP_{status}:{body[:200]}")
        self.status = status
        self.body = body
        self.explicit_rejection = 400 <= status < 500 and status not in (408, 429)
        self.ambiguous = not self.explicit_rejection


class GroupTransportAmbiguous(RuntimeError):
    pass


def is_timeout_error(exc: BaseException) -> bool:
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return True
    if isinstance(exc, urllib.error.URLError) and isinstance(getattr(exc, "reason", None), (TimeoutError, socket.timeout)):
        return True
    text = str(exc).lower()
    return "timed out" in text or "timeout" in text


class OpenCodeClient:
    def __init__(self, base_url: str, username: str, password: str, timeout: float = 60.0):
        if not base_url or not password:
            raise core.ConfigError("OpenCode base URL and password are required")
        self.base = base_url.rstrip("/")
        self.auth = "Basic " + base64.b64encode(f"{username}:{password}".encode()).decode()
        self.timeout = timeout

    def _req(self, method: str, path: str, body: Any = None, timeout: float | None = None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"Authorization": self.auth, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as resp:
                raw = resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            try:
                body_text = exc.read().decode("utf-8", "replace")
            except Exception:
                body_text = ""
            raise GroupHttpError(exc.code, body_text) from exc
        except Exception as exc:
            raise GroupTransportAmbiguous(f"{type(exc).__name__}: {str(exc)[:200]}") from exc
        try:
            return json.loads(raw) if raw.strip() else None
        except Exception as exc:
            raise GroupTransportAmbiguous("MALFORMED_HTTP_JSON") from exc

    def get(self, path: str, timeout: float | None = None):
        return self._req("GET", path, timeout=timeout)

    def post(self, path: str, body: Any = None, timeout: float | None = None):
        return self._req("POST", path, body, timeout=timeout)

    def session_info(self, sid: str):
        doc = self.get("/api/session/" + sid)
        if not isinstance(doc, dict) or not isinstance(doc.get("data"), dict):
            raise GroupTransportAmbiguous("SESSION_INFO_MALFORMED")
        return doc["data"]

    def create_session(self, title: str, directory: str, agent: str, model: dict[str, Any], metadata: dict[str, Any] | None = None):
        body = {"title": title, "agent": agent, "model": model, "location": {"directory": directory}}
        if metadata:
            body["metadata"] = metadata
        doc = self.post("/api/session", body)
        if not isinstance(doc, dict) or not isinstance(doc.get("data"), dict) or not doc["data"].get("id"):
            raise GroupTransportAmbiguous("CREATE_SESSION_MALFORMED")
        return doc["data"]

    def prompt(self, sid: str, text: str):
        return self.post("/api/session/" + sid + "/prompt", {"text": text})

    def _active_sessions(self) -> Any:
        doc = self.get("/api/session/active")
        if not isinstance(doc, dict):
            raise GroupTransportAmbiguous("ACTIVE_SESSIONS_MALFORMED")
        return doc.get("data")

    def wait_session(self, sid: str, timeout: float = 420.0, poll: float = 1.0):
        t0 = time.time(); last = None
        while time.time() - t0 < timeout:
            try:
                info = self.session_info(sid)
                active = self._active_sessions()
                if active is None:
                    raise GroupTransportAmbiguous("ACTIVE_SESSIONS_MISSING")
                is_active = sid in active
                last = info
                if not is_active:
                    outcome = info.get("outcome")
                    if is_terminal_success(outcome):
                        return {"ok": True, "elapsed_s": round(time.time() - t0, 3),
                                "session": info, "outcome": outcome}
                    if outcome is not None and outcome is not False and outcome != "":
                        return {"ok": False, "ambiguous_outcome": True, "outcome": outcome,
                                "elapsed_s": round(time.time() - t0, 3), "session": info}
            except Exception as exc:
                last = {"err": str(exc)}
            time.sleep(poll)
        return {"ok": False, "timeout": True, "elapsed_s": round(time.time() - t0, 3), "session": last}

    def interrupt(self, sid: str):
        try:
            return self.post("/api/session/" + sid + "/interrupt?resume=false")
        except Exception as exc:
            return {"error": str(exc)}

    def confirm_stopped(self, sid: str, deadline_s: float = 5.0, poll: float = 0.25) -> dict[str, Any]:
        t0 = time.time()
        last = None
        while time.time() - t0 < deadline_s:
            try:
                active = self._active_sessions()
                if active is None:
                    raise GroupTransportAmbiguous("ACTIVE_SESSIONS_MISSING")
                if sid not in active:
                    return {"confirmed": True, "elapsed_s": round(time.time() - t0, 3)}
                last = "still_active"
            except Exception as exc:
                last = f"{type(exc).__name__}:{str(exc)[:120]}"
            time.sleep(poll)
        return {"confirmed": False, "elapsed_s": round(time.time() - t0, 3), "reason": last or "deadline"}

    def session_messages(self, sid: str):
        out = []; cursor = None
        for _ in range(20):
            q = "/api/session/" + sid + "/message?limit=100"
            q += "&cursor=" + urllib.parse.quote(cursor, safe="") if cursor else "&order=asc"
            page = self.get(q)
            if not isinstance(page, dict):
                raise GroupTransportAmbiguous("MESSAGE_PAGE_MALFORMED")
            out.extend(page.get("data", []))
            cursor = (page.get("cursor") or {}).get("next")
            if not cursor:
                break
        return out

    def summarize_session(self, sid: str):
        info = self.session_info(sid)
        msgs = self.session_messages(sid)
        tools: dict[str, int] = {}; texts = []
        for msg in msgs:
            for content in msg.get("content") or []:
                if not isinstance(content, dict):
                    continue
                if content.get("type") == "tool":
                    name = content.get("name"); tools[name] = tools.get(name, 0) + 1
                elif content.get("type") == "text" and msg.get("type") == "assistant":
                    texts.append(content.get("text", ""))
        return {"session": info, "tools": tools, "final_text": texts[-1] if texts else None, "messages": len(msgs)}


def is_terminal_success(outcome: Any) -> bool:
    """Only an explicit successful terminal outcome is accepted; truthy is not enough."""
    if isinstance(outcome, str):
        return outcome.strip().casefold() in TERMINAL_SUCCESS
    if isinstance(outcome, dict):
        if outcome.get("error") not in (None, False, ""):
            return False
        if outcome.get("success") is False or outcome.get("ok") is False:
            return False
        for key in ("status", "type", "state", "result", "outcome"):
            val = outcome.get(key)
            if isinstance(val, str) and val.strip().casefold() in TERMINAL_SUCCESS:
                return True
        return False
    return False


def _journal(root: str, event: dict[str, Any]) -> None:
    core.append_jsonl(os.path.join(root, "results", "group_journal.jsonl"), {"utc": core.utc_now(), **event})


def aggregate_result_files_report(sessions_dir: str) -> dict[str, Any]:
    """Aggregate unique session costs (max cumulative per session) and flag gaps."""
    unique: dict[str, dict[str, Any]] = {}
    cost_by_session: dict[str, float] = {}
    missing_cost_agents: list[str] = []
    malformed_files: list[str] = []
    if not os.path.isdir(sessions_dir):
        return {"unique": unique, "missing_cost_agents": missing_cost_agents, "malformed_files": malformed_files}
    paths = [os.path.join(sessions_dir, n) for n in os.listdir(sessions_dir)
             if n.endswith((".result.json", ".session.json"))]
    history = os.path.join(sessions_dir, "history")
    if os.path.isdir(history):
        paths.extend(os.path.join(history, n) for n in os.listdir(history) if n.endswith(".json"))
    for path in sorted(paths):
        name = os.path.basename(path)
        try:
            with open(path, "r", encoding="utf-8") as handle:
                doc = json.load(handle)
            if not isinstance(doc, dict):
                malformed_files.append(name)
                continue
            sid = doc.get("session_id")
            agent = doc.get("agent") or name[:-len(".result.json")]
            if not sid:
                malformed_files.append(name)
                continue
            if doc.get("cost") is None:
                if sid in unique:
                    continue
                unique[sid] = {"agent": agent, "session_id": sid, "cost": None,
                               "utc_ended": doc.get("utc_ended"), "cost_missing": True}
                continue
            cost = float(doc["cost"])
            if not math.isfinite(cost) or cost < 0:
                malformed_files.append(name)
                continue
            if sid in cost_by_session:
                cost_by_session[sid] = max(cost_by_session[sid], cost)
            else:
                cost_by_session[sid] = cost
            prev = unique.get(sid)
            if prev is None or prev.get("cost") is None or cost >= float(prev.get("cost", -1.0)):
                unique[sid] = {"agent": doc.get("agent"), "session_id": sid, "cost": cost_by_session[sid],
                               "utc_ended": doc.get("utc_ended")}
            else:
                prev["cost"] = cost_by_session[sid]
        except Exception:
            malformed_files.append(name)
    for sid, row in unique.items():
        if sid in cost_by_session:
            row["cost"] = cost_by_session[sid]
    missing_cost_agents = [str(row.get("agent") or sid) for sid, row in unique.items()
                           if row.get("cost") is None]
    return {"unique": unique, "missing_cost_agents": sorted(set(missing_cost_agents)),
            "malformed_files": sorted(set(malformed_files))}


def aggregate_result_files(sessions_dir: str) -> dict[str, dict[str, Any]]:
    """Aggregate unique session costs from *.result.json, preferring the highest cumulative cost."""
    return aggregate_result_files_report(sessions_dir)["unique"]


def manifest_state(workdir: str, required_keys: tuple[str, ...] = core.REQUIRED_MANIFEST_KEYS) -> dict[str, Any]:
    path = os.path.join(workdir, "result.json")
    if not os.path.isfile(path):
        return {"present": False, "schema_ok": False, "path": path}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            doc = json.load(handle)
        if not isinstance(doc, dict):
            return {"present": True, "schema_ok": False, "error": "not_object", "path": path}
        missing = sorted(set(required_keys) - set(doc))
        type_errors = [k for k in ("status", "assets", "dependencies", "placement", "bindings", "tests", "blockers")
                       if k in doc and not isinstance(doc[k], {"status": str, "assets": list, "dependencies": list,
                                                               "placement": dict, "bindings": dict, "tests": list,
                                                               "blockers": list}[k])]
        return {"present": True, "schema_ok": not missing and not type_errors, "missing": missing,
                "type_errors": type_errors, "status": doc.get("status"), "path": path}
    except Exception as exc:
        return {"present": True, "schema_ok": False, "error": type(exc).__name__, "path": path}


def validate_barrier(workdir: str, **kwargs: Any) -> dict[str, Any]:
    """Strict barrier check: terminal status/identity/types/assets/scopes/stale/external readback."""
    return core.validate_agent_manifest(os.path.join(workdir, "result.json"), **kwargs)


def run_one(client: OpenCodeClient, spec: dict[str, Any], root: str, config: dict[str, Any]) -> dict[str, Any]:
    t0 = time.time()
    wd = spec["workdir"]; os.makedirs(wd, exist_ok=True)
    agent = spec["agent"]
    sessions_dir = os.path.join(root, "sessions")
    session_path = os.path.join(sessions_dir, agent + ".session.json")
    result_path = os.path.join(sessions_dir, agent + ".result.json")
    # Role files are convenience pointers, not the accounting ledger.
    # Preserve existing records before any replacement and refuse implicit
    # redispatch in a run that already has a session for this role.
    if os.path.exists(session_path) or os.path.exists(result_path):
        return {"agent": agent, "status": "RECONCILIATION_REQUIRED",
                "reconciliation_required": True, "error": "role_already_dispatched"}
    history_path = os.path.join(sessions_dir, "history", uuid.uuid4().hex + ".json")
    res: dict[str, Any] = {"agent": agent, "scope": spec.get("scope"), "workdir": wd,
                           "utc_started": core.utc_now(), "utc_start_epoch": time.time(),
                           "prompt_chars": len(spec.get("prompt", "")), "status": "STARTING"}
    try:
        created = client.create_session(spec["title"], wd, config.get("agent", "build"),
                                        spec.get("model") or config["model"],
                                        {"campaign": config.get("campaign", "C09"), "role": agent,
                                         "scope": spec.get("scope")})
        sid = created["id"]
    except GroupHttpError as exc:
        res.update(status="CREATE_ERROR", explicit_rejection=exc.explicit_rejection,
                   ambiguous_transport=exc.ambiguous, error=str(exc),
                   reconciliation_required=exc.ambiguous, utc_ended=core.utc_now(),
                   wall_s=round(time.time() - t0, 3), utc_end_epoch=time.time())
        core.atomic_write_json(result_path, res)
        _journal(root, {"event": "session_create_error", "agent": agent, "status": res["status"], "error": str(exc)})
        return res
    except Exception as exc:
        res.update(status="CREATE_AMBIGUOUS", ambiguous_transport=True, reconciliation_required=True,
                   error=f"{type(exc).__name__}: {str(exc)[:200]}", utc_ended=core.utc_now(),
                   wall_s=round(time.time() - t0, 3), utc_end_epoch=time.time())
        core.atomic_write_json(result_path, res)
        _journal(root, {"event": "session_create_ambiguous", "agent": agent, "error": res["error"]})
        return res
    res["session_id"] = sid
    res["status"] = "SESSION_CREATED"
    core.atomic_write_json(history_path, res)
    core.atomic_write_json(session_path, res)
    _journal(root, {"event": "session_created", "agent": agent, "session_id": sid, "workdir": wd})
    try:
        ack = client.prompt(sid, spec["prompt"])
        res["prompt_ack"] = ack.get("data", {}).get("id") if isinstance(ack, dict) and isinstance(ack.get("data"), dict) else None
        res["status"] = "PROMPT_SENT"
        core.atomic_write_json(session_path, res)
        _journal(root, {"event": "prompt_sent", "agent": agent, "session_id": sid, "ack": res["prompt_ack"]})
    except Exception as exc:
        timeout_ambiguous = is_timeout_error(exc) or not isinstance(exc, GroupHttpError) or exc.ambiguous
        status = "PROMPT_AMBIGUOUS" if timeout_ambiguous else "PROMPT_REJECTED"
        res.update(prompt_error=f"{type(exc).__name__}: {str(exc)[:300]}", status=status,
                   ambiguous_transport=timeout_ambiguous, explicit_rejection=not timeout_ambiguous,
                   reconciliation_required=timeout_ambiguous, utc_ended=core.utc_now(),
                   wall_s=round(time.time() - t0, 3), utc_end_epoch=time.time())
        # Never redispatch an ambiguous prompt.
        core.atomic_write_json(history_path, res)
        core.atomic_write_json(session_path, res)
        core.atomic_write_json(result_path, res)
        _journal(root, {"event": "prompt_error", "agent": agent, "session_id": sid,
                        "status": status, "error": res["prompt_error"], "redispatched": False})
        return res
    awaited = client.wait_session(sid, timeout=spec.get("max_wall_s", 420), poll=1.0)
    res["wait_ok"] = awaited.get("ok")
    res["wait_outcome"] = awaited.get("outcome")
    res["wall_s"] = round(time.time() - t0, 3)
    res["utc_end_epoch"] = time.time()
    if not awaited.get("ok"):
        if awaited.get("timeout"):
            res["timed_out"] = True
            res["interrupt"] = client.interrupt(sid)
            deadline = float(config.get("interrupt_confirm_timeout_s", 5.0))
            confirmation = client.confirm_stopped(sid, deadline_s=deadline)
            res["stop_confirmed"] = confirmation
            _journal(root, {"event": "interrupt", "agent": agent, "session_id": sid,
                            "confirmed": confirmation.get("confirmed")})
            if confirmation.get("confirmed"):
                res["status"] = "TIMEOUT_INTERRUPTED"
            else:
                res["status"] = "RECONCILIATION_REQUIRED"
                res["reconciliation_required"] = True
                res["stop_unconfirmed"] = True
        elif awaited.get("ambiguous_outcome"):
            res["status"] = "RECONCILIATION_REQUIRED"
            res["ambiguous_outcome"] = True
            res["reconciliation_required"] = True
        else:
            res["status"] = "FAILED"
    try:
        summary = client.summarize_session(sid)
        res.update(session=summary["session"], tools=summary["tools"],
                   final_text=summary["final_text"], messages=summary["messages"])
    except Exception as exc:
        res["summary_error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
        res["summary_ambiguous"] = True
    if awaited.get("ok") and isinstance(awaited.get("outcome"), (str, dict)):
        outcome = awaited.get("outcome")
        if not is_terminal_success(outcome):
            res["status"] = "RECONCILIATION_REQUIRED"
            res["reconciliation_required"] = True
        elif res.get("summary_error"):
            res["status"] = "RECONCILIATION_REQUIRED"
            res["reconciliation_required"] = True
        else:
            res["status"] = "OK"
    res.setdefault("status", "FAILED")
    session = res.get("session") or {}
    res["cost"] = session.get("cost")
    if res.get("cost") is None and isinstance(awaited.get("session"), dict):
        res["cost"] = awaited["session"].get("cost")
    res["cost_missing"] = res.get("cost") is None
    res["manifest"] = manifest_state(wd)
    res["utc_ended"] = core.utc_now()
    core.atomic_write_json(history_path, res)
    core.atomic_write_json(result_path, res)
    _journal(root, {"event": "session_result", "agent": agent, "session_id": sid,
                    "status": res["status"], "cost": res.get("cost"),
                    "cost_missing": res["cost_missing"],
                    "manifest_status": (res.get("manifest") or {}).get("status")})
    return res


def _supervisor_cost(client: OpenCodeClient, sid: str) -> tuple[float | None, str | None]:
    try:
        info = client.session_info(sid)
        cost = info.get("cost")
        if cost is None:
            return None, "supervisor_cost_missing"
        return float(cost), None
    except Exception as exc:
        return None, f"supervisor_cost_unavailable:{type(exc).__name__}"


def run_group(client: OpenCodeClient, specs: list[dict[str, Any]], root: str, config: dict[str, Any],
              sup_sid: str, sup_base: float, budget: float, max_workers: int = 4) -> dict[str, Any]:
    root = os.path.abspath(root)
    os.makedirs(os.path.join(root, "results"), exist_ok=True)
    if not isinstance(specs, list) or not specs:
        summary = {"phase": "STOP_FAILED", "ok": False, "errors": ["empty_specs"],
                   "budget_mode": "indicative_precheck_not_hard_cap"}
        _journal(root, {"event": "group_end", "phase": summary["phase"], "ok": False})
        return summary
    for sp in specs:
        if not isinstance(sp, dict) or not sp.get("agent") or not sp.get("workdir") or not sp.get("prompt"):
            summary = {"phase": "STOP_FAILED", "ok": False, "errors": ["invalid_spec"],
                       "budget_mode": "indicative_precheck_not_hard_cap"}
            _journal(root, {"event": "group_end", "phase": summary["phase"], "ok": False})
            return summary
    roles = [sp["agent"] for sp in specs]
    if len(set(roles)) != len(roles) or any(
            os.path.exists(os.path.join(root, "sessions", role + suffix))
            for role in roles for suffix in (".session.json", ".result.json")):
        return {"phase": "RECONCILIATION_REQUIRED", "ok": False,
                "errors": ["duplicate_or_previously_dispatched_role"]}
    sup_now, sup_err = _supervisor_cost(client, sup_sid)
    prior_report = aggregate_result_files_report(os.path.join(root, "sessions"))
    if sup_now is None or sup_err:
        summary = {"phase": "STOP_AMBIGUOUS", "ok": False, "error": sup_err,
                   "missing_costs": ["supervisor"], "budget_mode": "indicative_precheck_not_hard_cap"}
        _journal(root, {"event": "group_end", "phase": summary["phase"], "ok": False, "error": sup_err})
        return summary
    if prior_report["missing_cost_agents"] or prior_report["malformed_files"]:
        summary = {"phase": "STOP_AMBIGUOUS", "ok": False,
                   "missing_costs": prior_report["missing_cost_agents"],
                   "malformed_files": prior_report["malformed_files"],
                   "budget_mode": "indicative_precheck_not_hard_cap"}
        _journal(root, {"event": "group_end", "phase": summary["phase"], "ok": False,
                        "missing_costs": summary["missing_costs"]})
        return summary
    prior = {sid: float(row["cost"]) for sid, row in prior_report["unique"].items() if row.get("cost") is not None}
    est = sup_now - float(sup_base) + sum(prior.values())
    _journal(root, {"event": "group_start", "specs": [sp.get("agent") for sp in specs],
                    "marginal_est_before": round(est, 8), "budget_threshold": budget})
    if est >= float(budget):
        summary = {"phase": "STOP_BUDGET", "ok": False, "marginal_est_before": round(est, 6),
                   "budget_threshold": budget, "budget_mode": "indicative_precheck_not_hard_cap"}
        _journal(root, {"event": "group_end", "phase": "STOP_BUDGET", "ok": False})
        return summary
    results = []
    workers = min(4, int(max_workers), len(specs))
    if workers < 1:
        workers = 1
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(run_one, client, sp, root, config): sp for sp in specs}
        for future in concurrent.futures.as_completed(futures):
            sp = futures[future]
            try:
                rec = future.result()
            except Exception as exc:
                rec = {"agent": sp.get("agent"), "scope": sp.get("scope"), "status": "THREAD_ERROR",
                       "error": f"{type(exc).__name__}: {str(exc)[:200]}",
                       "ambiguous_transport": True, "reconciliation_required": True, "cost_missing": True}
            results.append(rec)
            if rec.get("error") != "role_already_dispatched":
                core.atomic_write_json(os.path.join(root, "sessions", str(sp["agent"]) + ".result.json"), rec)
            _journal(root, {"event": "result_persisted", "agent": sp.get("agent"),
                            "session_id": rec.get("session_id"), "status": rec.get("status")})
    sup_end, sup_end_err = _supervisor_cost(client, sup_sid)
    report = aggregate_result_files_report(os.path.join(root, "sessions"))
    cost_rows = list(report["unique"].values())
    agents_cost = round(sum(float(r["cost"]) for r in cost_rows if r.get("cost") is not None), 8)
    missing_costs: list[str] = list(report["missing_cost_agents"])
    for r in results:
        if r.get("cost") is None:
            missing_costs.append(str(r.get("agent") or "unknown"))
    if sup_end is None or sup_end_err:
        missing_costs.append("supervisor")
    sup_delta = round(sup_end - float(sup_base), 8) if sup_end is not None else None
    marginal = round(sup_delta + agents_cost, 8) if sup_delta is not None else None
    bad = [r for r in results if r.get("status") != "OK"]
    ambiguous = [r for r in results if r.get("reconciliation_required") or r.get("ambiguous_transport")]
    all_ok = (not bad and not ambiguous and not missing_costs and sup_end is not None
              and not report["malformed_files"])
    if ambiguous or report["malformed_files"]:
        phase = "RECONCILIATION_REQUIRED"
    elif bad or missing_costs or sup_end is None:
        phase = "STOP_FAILED"
    else:
        phase = "group_done"
    summary = {"phase": phase, "ok": all_ok, "utc": core.utc_now(),
               "budget_mode": "indicative_precheck_not_hard_cap",
               "budget_threshold": budget,
               "results": [{"agent": r.get("agent"), "session_id": r.get("session_id"),
                            "status": r.get("status"), "wall_s": r.get("wall_s"),
                            "cost": r.get("cost"), "tools": r.get("tools"),
                            "manifest": r.get("manifest"),
                            "reconciliation_required": bool(r.get("reconciliation_required")),
                            "ambiguous_transport": bool(r.get("ambiguous_transport")),
                            "final_head": (r.get("final_text") or "")[:700]} for r in results],
               "supervisor_delta": sup_delta, "agents_unique_cost": agents_cost,
               "marginal_total": marginal,
               "missing_costs": sorted(set(missing_costs)),
               "malformed_files": report["malformed_files"]}
    core.atomic_write_json(os.path.join(root, "sessions", "group_" + str(int(time.time())) + ".summary.json"), summary)
    _journal(root, {"event": "group_end", "phase": phase, "ok": all_ok,
                    "missing_costs": summary["missing_costs"]})
    return summary


def main(argv: list[str] | None = None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Run a bounded group of OpenCode build sessions")
    parser.add_argument("--config", required=True); parser.add_argument("--specs", required=True)
    parser.add_argument("--budget", type=float, default=None); parser.add_argument("--max-workers", type=int, default=4)
    args = parser.parse_args(argv)
    try:
        cfg = core.load_config(args.config)
        root = os.path.abspath(cfg["root"])
        oc_cfg = cfg["opencode"]
        password = os.environ.get(oc_cfg["password_env"])
        if not password:
            raise core.ConfigError("missing OpenCode password environment variable")
        client = OpenCodeClient(oc_cfg["base_url"], oc_cfg.get("username", "opencode"), password)
        with open(os.path.abspath(args.specs), encoding="utf-8") as handle:
            specs = json.load(handle)
        if not isinstance(specs, list):
            raise core.ConfigError("specs must be a JSON list")
        sup_path = os.path.join(root, "baseline", "supervisor_session_initial.json")
        if not os.path.isfile(sup_path):
            print(json.dumps({"phase": "STOP_AMBIGUOUS", "ok": False,
                              "error": "missing_supervisor_baseline_before_preparation",
                              "path": sup_path}))
            return 1
        with open(sup_path, encoding="utf-8") as handle:
            sup = json.load(handle)
        if not isinstance(sup, dict) or not sup.get("id") or sup.get("cost") is None:
            print(json.dumps({"phase": "STOP_AMBIGUOUS", "ok": False,
                              "error": "invalid_supervisor_baseline"}))
            return 1
        budget = args.budget if args.budget is not None else float(cfg.get("budget_usd", 0.15))
        summary = run_group(client, specs, root, cfg, sup["id"], float(sup["cost"]), budget, args.max_workers)
    except Exception as exc:
        print(json.dumps({"phase": "STOP_FAILED", "ok": False,
                          "error": f"{type(exc).__name__}: {str(exc)[:300]}"}))
        return 1
    print(json.dumps({k: v for k, v in summary.items() if k != "results"}, ensure_ascii=False))
    return 0 if summary.get("ok") is True else 1


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from tools.c09_orchestration import core  # noqa: E402
    sys.exit(main())
