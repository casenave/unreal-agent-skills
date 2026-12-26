"""Portable OpenCode session-group runner (no embedded credentials or paths).

Adapted from the C07/C08 advance launcher. Reads credentials and endpoints from
environment variables declared in the config; never logs secrets.
"""
from __future__ import annotations

import base64
import concurrent.futures
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from . import core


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
        with urllib.request.urlopen(req, timeout=timeout or self.timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw.strip() else None

    def get(self, path: str, timeout: float | None = None):
        return self._req("GET", path, timeout=timeout)

    def post(self, path: str, body: Any = None, timeout: float | None = None):
        return self._req("POST", path, body, timeout=timeout)

    def session_info(self, sid: str):
        return self.get("/api/session/" + sid)["data"]

    def create_session(self, title: str, directory: str, agent: str, model: dict[str, Any], metadata: dict[str, Any] | None = None):
        body = {"title": title, "agent": agent, "model": model, "location": {"directory": directory}}
        if metadata:
            body["metadata"] = metadata
        return self.post("/api/session", body)["data"]

    def prompt(self, sid: str, text: str):
        return self.post("/api/session/" + sid + "/prompt", {"text": text})

    def wait_session(self, sid: str, timeout: float = 420.0, poll: float = 1.0):
        t0 = time.time(); last = None
        while time.time() - t0 < timeout:
            try:
                info = self.session_info(sid)
                active = self.get("/api/session/active").get("data", {})
                last = info
                if sid not in active and info.get("outcome"):
                    return {"ok": True, "elapsed_s": round(time.time() - t0, 3), "session": info}
            except Exception as exc:
                last = {"err": str(exc)}
            time.sleep(poll)
        return {"ok": False, "timeout": True, "elapsed_s": round(time.time() - t0, 3), "session": last}

    def interrupt(self, sid: str):
        try:
            return self.post("/api/session/" + sid + "/interrupt?resume=false")
        except Exception as exc:
            return {"error": str(exc)}

    def session_messages(self, sid: str):
        out = []; cursor = None
        for _ in range(20):
            q = "/api/session/" + sid + "/message?limit=100"
            q += "&cursor=" + urllib.parse.quote(cursor, safe="") if cursor else "&order=asc"
            page = self.get(q)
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


def aggregate_result_files(sessions_dir: str) -> dict[str, dict[str, Any]]:
    """Aggregate unique session costs from *.result.json, preferring the highest cumulative cost."""
    unique: dict[str, dict[str, Any]] = {}
    if not os.path.isdir(sessions_dir):
        return unique
    for name in sorted(os.listdir(sessions_dir)):
        if not name.endswith(".result.json"):
            continue
        try:
            with open(os.path.join(sessions_dir, name), "r", encoding="utf-8") as handle:
                doc = json.load(handle)
            sid = doc.get("session_id")
            if not sid or doc.get("cost") is None:
                continue
            cost = float(doc["cost"])
            prev = unique.get(sid)
            if prev is None or cost >= float(prev.get("cost", -1.0)):
                unique[sid] = {"agent": doc.get("agent"), "session_id": sid, "cost": cost,
                               "utc_ended": doc.get("utc_ended")}
        except Exception:
            continue
    return unique


def manifest_state(workdir: str, required_keys: tuple[str, ...] = ("status", "assets", "dependencies", "placement", "bindings", "tests", "blockers")) -> dict[str, Any]:
    path = os.path.join(workdir, "result.json")
    if not os.path.isfile(path):
        return {"present": False, "schema_ok": False, "path": path}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            doc = json.load(handle)
        missing = sorted(set(required_keys) - set(doc)) if isinstance(doc, dict) else sorted(required_keys)
        return {"present": True, "schema_ok": not missing, "missing": missing,
                "status": doc.get("status") if isinstance(doc, dict) else None, "path": path}
    except Exception as exc:
        return {"present": True, "schema_ok": False, "error": type(exc).__name__, "path": path}


def run_one(client: OpenCodeClient, spec: dict[str, Any], root: str, config: dict[str, Any]) -> dict[str, Any]:
    t0 = time.time()
    wd = spec["workdir"]; os.makedirs(wd, exist_ok=True)
    created = client.create_session(spec["title"], wd, config.get("agent", "build"), spec.get("model") or config["model"],
                                    {"campaign": config.get("campaign", "C09"), "role": spec["agent"], "scope": spec["scope"]})
    sid = created["id"]
    res: dict[str, Any] = {"agent": spec["agent"], "session_id": sid, "scope": spec["scope"], "workdir": wd,
                           "utc_started": core.utc_now(), "utc_start_epoch": time.time(), "prompt_chars": len(spec["prompt"])}
    core.atomic_write_json(os.path.join(root, "sessions", spec["agent"] + ".session.json"), res)
    try:
        ack = client.prompt(sid, spec["prompt"])
        res["prompt_ack"] = ack.get("data", {}).get("id") if isinstance(ack, dict) else None
    except Exception as exc:
        res.update(prompt_error=str(exc), status="PROMPT_ERROR", utc_ended=core.utc_now(), wall_s=round(time.time() - t0, 3), utc_end_epoch=time.time())
        return res
    awaited = client.wait_session(sid, timeout=spec.get("max_wall_s", 420), poll=1.0)
    res["wait_ok"] = awaited.get("ok"); res["wall_s"] = round(time.time() - t0, 3); res["utc_end_epoch"] = time.time()
    if not awaited.get("ok"):
        res["timed_out"] = True; res["interrupt"] = client.interrupt(sid); time.sleep(1.5)
    try:
        summary = client.summarize_session(sid)
        res.update(session=summary["session"], tools=summary["tools"], final_text=summary["final_text"], messages=summary["messages"])
    except Exception as exc:
        res["summary_error"] = str(exc)
    res["utc_ended"] = core.utc_now()
    res["status"] = "OK" if res.get("wait_ok") else "TIMEOUT_INTERRUPTED"
    res["cost"] = (res.get("session") or {}).get("cost")
    res["manifest"] = manifest_state(wd)
    return res


def run_group(client: OpenCodeClient, specs: list[dict[str, Any]], root: str, config: dict[str, Any],
              sup_sid: str, sup_base: float, budget: float, max_workers: int = 4) -> dict[str, Any]:
    # Budget precheck: supervisor delta + unique prior agent sessions.
    sup_now = float(client.session_info(sup_sid)["cost"])
    prior = {sid: float(row["cost"]) for sid, row in aggregate_result_files(os.path.join(root, "sessions")).items()}
    est = sup_now - sup_base + sum(prior.values())
    if est >= budget:
        return {"phase": "STOP_BUDGET", "marginal_est_before": round(est, 6), "budget_threshold": budget}
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(4, max_workers, len(specs))) as pool:
        futures = {pool.submit(run_one, client, sp, root, config): sp for sp in specs}
        for future in concurrent.futures.as_completed(futures):
            sp = futures[future]
            try:
                rec = future.result()
            except Exception as exc:
                rec = {"agent": sp["agent"], "status": "THREAD_ERROR", "error": str(exc)}
            results.append(rec)
            core.atomic_write_json(os.path.join(root, "sessions", sp["agent"] + ".result.json"), rec)
    sup_end = float(client.session_info(sup_sid)["cost"])
    cost_rows = list(aggregate_result_files(os.path.join(root, "sessions")).values())
    summary = {"phase": "group_done", "utc": core.utc_now(),
               "results": [{"agent": r.get("agent"), "session_id": r.get("session_id"), "status": r.get("status"),
                            "wall_s": r.get("wall_s"), "cost": r.get("cost"), "tools": r.get("tools"),
                            "manifest": r.get("manifest"),
                            "final_head": (r.get("final_text") or "")[:700]} for r in results],
               "supervisor_delta": round(sup_end - sup_base, 8), "agents_unique_cost": round(sum(r["cost"] for r in cost_rows), 8),
               "marginal_total": round(sup_end - sup_base + sum(r["cost"] for r in cost_rows), 8)}
    core.atomic_write_json(os.path.join(root, "sessions", "group_" + str(int(time.time())) + ".summary.json"), summary)
    return summary


def main(argv: list[str] | None = None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Run a bounded group of OpenCode build sessions")
    parser.add_argument("--config", required=True); parser.add_argument("--specs", required=True)
    parser.add_argument("--budget", type=float, default=None); parser.add_argument("--max-workers", type=int, default=4)
    args = parser.parse_args(argv)
    cfg = core.load_config(args.config)
    root = cfg["root"]; oc_cfg = cfg["opencode"]
    client = OpenCodeClient(oc_cfg["base_url"], oc_cfg.get("username", "opencode"), os.environ[oc_cfg["password_env"]])
    specs = json.load(open(args.specs, encoding="utf-8"))
    sup_path = os.path.join(root, "baseline", "supervisor_session_initial.json")
    sup = json.load(open(sup_path, encoding="utf-8"))
    budget = args.budget if args.budget is not None else float(cfg.get("budget_usd", 0.15))
    summary = run_group(client, specs, root, cfg, sup["id"], float(sup["cost"]), budget, args.max_workers)
    print(json.dumps({k: v for k, v in summary.items() if k != "results"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from tools.c09_orchestration import core  # noqa: E402
    sys.exit(main())
