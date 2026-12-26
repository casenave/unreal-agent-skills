"""Portable UE MCP write wrapper with external scope locks and shared writer caps.

The wrapper is intentionally independent of OpenCode and of any user path.
Generate one small ue.py per agent that calls ``run(...)`` with a root, port,
config name, agent id and write scope. Every Unreal write must go through it.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import sys
import time
from typing import Any

from . import core

PROTO = "2025-06-18"
DEFAULT_LIMITS = {"C09": {"global": 2, "ports": {8000: 2}}}
FORBIDDEN = [
    ".save_directory(", ".save_dirty_packages(", ".save_all_dirty_levels(",
    ".save_packages(", ".save_loaded_packages(", ".delete_directory(",
    ".delete_asset(", ".delete_selected_assets(", "EditorAssetLibrary.delete_directory",
    "EditorAssetLibrary.delete_asset",
]
_TOOLSET = "editor_toolset.toolsets.python_scripting.PythonScriptingTools"
_SAVE_PATH_RE = re.compile(r"""save_asset\s*\(\s*(['"])(/Game/[^'"]+)\1""")


def normalize_limits(limits: dict[str, dict[str, Any]] | None, default: dict[str, dict[str, Any]] | None = None) -> dict[str, dict[str, Any]]:
    """Normalize JSON config port keys (strings) to integer ports."""
    source = limits if limits is not None else (default or DEFAULT_LIMITS)
    out: dict[str, dict[str, Any]] = {}
    for name, cap in source.items():
        out[str(name)] = {
            "global": int(cap.get("global", 1)),
            "ports": {int(k): int(v) for k, v in (cap.get("ports") or {}).items()},
        }
    return out


def scope_guard_violations(content: str, scope: str) -> list[str]:
    """Static best-effort guard for literal save_asset targets outside scope.

    Dynamic object saves (save_loaded_asset(obj)) cannot be resolved statically;
    wrapper logs and post-task hash snapshots remain required evidence.
    """
    allowed = core.normalize_scope(scope)
    hits: list[str] = []
    for match in _SAVE_PATH_RE.finditer(content):
        target = match.group(2).split(".")[0].rstrip("/")
        if not (target == allowed or target.startswith(allowed + "/")):
            hits.append(target)
    return sorted(set(hits))


def parse_rpc(raw: str):
    try:
        return json.loads(raw)
    except Exception:
        data: list[str] = []
        for line in raw.splitlines():
            if line.startswith("data:"):
                data.append(line[5:].strip())
            elif not line.strip() and data:
                try:
                    return json.loads("\n".join(data))
                except Exception:
                    data = []
        if data:
            try:
                return json.loads("\n".join(data))
            except Exception:
                pass
    return None


class Mcp:
    def __init__(self, host: str, port: int, timeout_s: int, client_name: str):
        self.conn = http.client.HTTPConnection(host, port, timeout=timeout_s)
        self.sid: str | None = None
        self.proto = PROTO
        self.req_id = 0
        self._rpc("initialize", {"protocolVersion": PROTO, "capabilities": {}, "clientInfo": {"name": client_name, "version": "1.0"}})
        self._rpc("notifications/initialized", {}, notification=True)

    def _raw(self, msg: dict[str, Any], notification: bool = False) -> dict[str, Any]:
        headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "MCP-Protocol-Version": self.proto}
        if self.sid:
            headers["Mcp-Session-Id"] = self.sid
        self.conn.request("POST", "/mcp", body=json.dumps(msg, ensure_ascii=False).encode("utf-8"), headers=headers)
        resp = self.conn.getresponse()
        raw = resp.read().decode("utf-8", "replace")
        hdrs = {k.lower(): v for k, v in resp.getheaders()}
        if not self.sid and "mcp-session-id" in hdrs:
            self.sid = hdrs["mcp-session-id"]
        return {"status": resp.status, "raw": raw}

    def _rpc(self, method: str, params: dict[str, Any] | None = None, notification: bool = False):
        self.req_id += 1
        msg: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if not notification:
            msg["id"] = self.req_id
        if params is not None:
            msg["params"] = params
        rpc = parse_rpc(self._raw(msg, notification)["raw"])
        if isinstance(rpc, dict) and "error" in rpc:
            raise RuntimeError("MCP_RPC_ERROR:" + json.dumps(rpc["error"])[:300])
        if method == "initialize" and isinstance(rpc, dict):
            self.proto = str((rpc.get("result") or {}).get("protocolVersion") or PROTO)
        return rpc

    def execute_python(self, content: str, timeout_s: int) -> dict[str, Any]:
        self.conn.timeout = timeout_s
        t0 = time.monotonic_ns()
        rpc = self._rpc("tools/call", {"name": "call_tool", "arguments": {
            "toolset_name": _TOOLSET, "tool_name": "execute_python",
            "arguments": {"script": {"language": "Python", "content": content}}}})
        duration_ms = round((time.monotonic_ns() - t0) / 1e6, 3)
        is_error = None; text = None; rv = None; rpc_error = None
        if isinstance(rpc, dict):
            if "error" in rpc:
                is_error = True; text = json.dumps(rpc["error"], ensure_ascii=False); rpc_error = rpc["error"]
            else:
                result = rpc.get("result") or {}
                is_error = bool(result.get("isError"))
                texts = [c.get("text") for c in (result.get("content") or []) if isinstance(c, dict) and c.get("type") == "text"]
                text = "\n".join(t for t in texts if isinstance(t, str))
                if text:
                    try:
                        parsed = json.loads(text)
                        if isinstance(parsed, dict) and "returnValue" in parsed:
                            rv = parsed["returnValue"]
                    except Exception:
                        pass
        return {"is_error": is_error, "content_text": text, "return_value": rv, "rpc_error": rpc_error,
                "duration_ms": duration_ms, "t0_mono_ns": t0, "t1_mono_ns": time.monotonic_ns()}

    def close(self) -> None:
        try:
            if self.sid:
                self.conn.request("DELETE", "/mcp", headers={"Mcp-Session-Id": self.sid, "MCP-Protocol-Version": self.proto})
                self.conn.getresponse().read()
        except Exception:
            pass
        try:
            self.conn.close()
        except Exception:
            pass


def run(*, root: str, port: int, config: str, agent: str, scope: str, script: str | None = None,
        code: str | None = None, timeout_s: int = 120, locks_root: str | None = None,
        limits: dict[str, dict[str, Any]] | None = None, host: str = "127.0.0.1",
        max_retries: int = 3) -> int:
    """Execute a Python script against UE MCP under external locks and caps."""
    limits = normalize_limits(limits, DEFAULT_LIMITS)
    if config not in limits:
        raise ValueError("BAD_CONFIG")
    cap = limits[config]
    if int(port) not in cap["ports"]:
        raise ValueError("BAD_PORT_FOR_CONFIG")
    scope = core.normalize_scope(scope)
    content = code if code is not None else open(script, "r", encoding="utf-8-sig").read()
    log_path = os.path.join(root, "logs", config, agent, core.utc_now().replace(":", "").replace("-", "") + "_" + str(os.getpid()) + ".json")
    rec: dict[str, Any] = {
        "utc_start": core.utc_now(), "port": int(port), "config": config, "agent": agent, "scope": scope,
        "script_path": script, "script_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        "script_chars": len(content), "pid": os.getpid(), "status": "START", "attempts": [], "locks": [], "wait_ms": 0,
    }
    t_all = time.monotonic()
    hits = [tok for tok in FORBIDDEN if tok in content]
    if hits:
        rec.update(status="REJECTED_STATIC_GUARD", errors=["forbidden tokens: " + ", ".join(hits)], duration_ms=round((time.monotonic() - t_all) * 1000, 3))
        core.atomic_write_json(log_path, rec)
        print(json.dumps({"status": rec["status"], "errors": rec["errors"], "log": log_path}, ensure_ascii=False))
        return 2
    scope_violations = scope_guard_violations(content, scope)
    if scope_violations:
        rec.update(status="REJECTED_SCOPE_GUARD", errors=["out-of-scope save targets: " + ", ".join(scope_violations)], duration_ms=round((time.monotonic() - t_all) * 1000, 3))
        core.atomic_write_json(log_path, rec)
        print(json.dumps({"status": rec["status"], "errors": rec["errors"], "log": log_path}, ensure_ascii=False))
        return 2
    last = None
    cli = None
    try:
        with core.writer_lease(locks_root or os.path.join(root, "locks"), port=int(port), config=config, owner=f"{config}:{agent}:{os.getpid()}",
                               scope=scope, global_max=int(cap["global"]), port_max=int(cap["ports"][int(port)]), timeout_s=120.0) as lease:
            rec["wait_ms"] = lease["wait_ms"]
            rec["locks"] = lease["locks"]
            cli = Mcp(host, int(port), timeout_s, "c09-lock-" + config + "-" + agent)
            for attempt in range(1, max_retries + 1):
                r = cli.execute_python(content, timeout_s)
                decision = core.retry_decision(attempt, max_retries, r.get("is_error"), r.get("content_text"))
                rec["attempts"].append({
                    "attempt": attempt, "utc": core.utc_now(), "is_error": r.get("is_error"),
                    "http_or_duration_ms": r.get("duration_ms"), "slow_task_rejected": decision["slow_task_rejected"],
                    "content_head": (r.get("content_text") or "")[:500], "rpc_error": r.get("rpc_error"),
                })
                last = r
                if decision["retry"]:
                    time.sleep(0.25)
                    continue
                break
        rec["status"] = "ERROR" if last and last.get("is_error") else "OK"
        rec["is_error"] = last.get("is_error") if last else None
        rec["content_text"] = last.get("content_text") if last else None
        rec["return_value"] = last.get("return_value") if last else None
        rec["engine_duration_ms"] = last.get("duration_ms") if last else None
    except Exception as exc:
        rec["status"] = "WRAPPER_ERROR"
        rec["error"] = type(exc).__name__ + ": " + str(exc)[:500]
    finally:
        if cli is not None:
            cli.close()
        rec["duration_ms"] = round((time.monotonic() - t_all) * 1000, 3)
        rec["utc_end"] = core.utc_now()
        core.atomic_write_json(log_path, rec)
    out: dict[str, Any] = {"status": rec["status"], "attempts": len(rec["attempts"]), "wait_ms": rec["wait_ms"], "duration_ms": rec["duration_ms"], "log": log_path}
    if rec["status"] in ("OK", "ERROR") and last is not None:
        if rec["status"] == "OK" and last.get("return_value") is not None:
            out["result"] = last["return_value"]
        else:
            out["error_head"] = (last.get("content_text") or rec.get("error") or "")[:2500]
    else:
        out["error_head"] = rec.get("error") or rec.get("errors")
    print(json.dumps(out, ensure_ascii=False))
    return 0 if rec["status"] == "OK" else 1


def main(argv: list[str] | None = None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description="C09 scope-locked UE MCP wrapper")
    parser.add_argument("--root", required=True); parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--config", default="C09"); parser.add_argument("--agent", required=True)
    parser.add_argument("--scope", required=True); parser.add_argument("--script"); parser.add_argument("--code")
    parser.add_argument("--timeout", type=int, default=180); parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args(argv)
    if not args.script and args.code is None:
        parser.error("--script or --code is required")
    return run(root=args.root, port=args.port, config=args.config, agent=args.agent, scope=args.scope,
               script=args.script, code=args.code, timeout_s=args.timeout, host=args.host)


if __name__ == "__main__":
    sys.exit(main())
