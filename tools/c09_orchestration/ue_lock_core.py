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
import uuid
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
_SLOW_TASK_MSG = "Not run: the Unreal Editor is running a slow task, which blocks editor tools. This call made no changes."
_NESTED_ERROR_KEYS = {"error", "exception", "traceback", "error_message", "python_error", "native_error"}
_NESTED_FAIL_STATUSES = {"error", "failed", "fail", "exception", "traceback"}


class McpError(RuntimeError):
    def __init__(self, kind: str, message: str, *, explicit_rejection: bool = False,
                 no_mutation: bool = False, ambiguous: bool = False, http_status: int | None = None):
        super().__init__(f"{kind}:{message}")
        self.kind = kind
        self.message = message
        self.explicit_rejection = explicit_rejection
        self.no_mutation = no_mutation
        self.ambiguous = ambiguous
        self.http_status = http_status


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

    Dynamic object saves (save_loaded_asset(obj)), computed paths and direct MCP
    calls cannot be resolved statically; wrapper logs and post-task hash
    snapshots remain required evidence. This is not a sandbox.
    """
    allowed = core.canonical_scope(scope)
    hits: list[str] = []
    for match in _SAVE_PATH_RE.finditer(content):
        target = match.group(2).split(".")[0].rstrip("/")
        if not (target.casefold() == allowed or target.casefold().startswith(allowed + "/")):
            hits.append(target)
    return sorted(set(hits))


def parse_rpc(raw: str):
    """Parse JSON or SSE JSON-RPC; return None on malformed input."""
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        data: list[str] = []
        for line in raw.splitlines():
            if line.startswith("data:"):
                data.append(line[5:].strip())
            elif not line.strip() and data:
                try:
                    parsed = json.loads("\n".join(data))
                    if isinstance(parsed, dict):
                        return parsed
                except Exception:
                    pass
                data = []
        if data:
            try:
                parsed = json.loads("\n".join(data))
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                pass
    return None


def _is_true(value: Any) -> bool:
    return value is True or (isinstance(value, str) and value.strip().lower() in {"true", "1", "yes"})


def _nest_errors(value: Any, path: str = "$") -> list[str]:
    """Detect native/Python errors nested inside an otherwise successful envelope."""
    hits: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            low = str(key).casefold()
            here = f"{path}.{key}"
            if low in _NESTED_ERROR_KEYS and item not in (None, False, "", [], {}):
                hits.append(f"{here}={str(item)[:120]}")
            elif low in {"success", "ok"} and item is False:
                hits.append(f"{here}=false")
            elif low in {"iserror", "is_error"} and _is_true(item):
                hits.append(f"{here}=true")
            elif low in {"status", "result"} and isinstance(item, str) and item.casefold() in _NESTED_FAIL_STATUSES:
                hits.append(f"{here}={item}")
            elif low in {"errors"} and isinstance(item, list) and item:
                hits.append(f"{here}[{len(item)}]")
            if isinstance(item, (dict, list)):
                hits.extend(_nest_errors(item, here))
            elif isinstance(item, str) and ("Traceback (most recent call last)" in item or "PythonError" in item):
                hits.append(f"{here}:traceback")
    elif isinstance(value, list):
        for i, item in enumerate(value):
            hits.extend(_nest_errors(item, f"{path}[{i}]"))
    elif isinstance(value, str):
        if "Traceback (most recent call last)" in value or "PythonError" in value:
            hits.append(f"{path}:traceback")
    return hits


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
        try:
            self.conn.request("POST", "/mcp", body=json.dumps(msg, ensure_ascii=False).encode("utf-8"), headers=headers)
            resp = self.conn.getresponse()
            raw = resp.read().decode("utf-8", "replace")
            status = resp.status
            hdrs = {k.lower(): v for k, v in resp.getheaders()}
        except Exception as exc:
            raise McpError("TRANSPORT_AMBIGUOUS", f"{type(exc).__name__}: {str(exc)[:200]}", ambiguous=True) from exc
        if not self.sid and "mcp-session-id" in hdrs:
            self.sid = hdrs["mcp-session-id"]
        if status < 200 or status >= 300:
            explicit = status in (401, 403, 404, 405, 415)
            raise McpError("HTTP_NON2XX", f"status={status} body={raw[:300]}",
                           explicit_rejection=explicit, no_mutation=explicit,
                           ambiguous=not explicit, http_status=status)
        return {"status": status, "raw": raw, "headers": hdrs}

    def _rpc(self, method: str, params: dict[str, Any] | None = None, notification: bool = False):
        self.req_id += 1
        msg: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if not notification:
            msg["id"] = self.req_id
        if params is not None:
            msg["params"] = params
        raw_rec = self._raw(msg, notification)
        # MCP servers may acknowledge notifications with HTTP 202 and an empty body.
        if notification and raw_rec["status"] in (202, 204) and not raw_rec["raw"].strip():
            return {}
        rpc = parse_rpc(raw_rec["raw"])
        if rpc is None:
            raise McpError("MALFORMED_RPC_RESPONSE", f"status={raw_rec['status']} malformed JSON/SSE", ambiguous=True,
                           http_status=raw_rec["status"])
        if "error" in rpc and rpc["error"] is not None:
            err = rpc["error"]
            explicit = isinstance(err, dict) and err.get("code") in (-32600, -32601, -32602)
            raise McpError("MCP_RPC_ERROR", json.dumps(err, ensure_ascii=False)[:300],
                           explicit_rejection=explicit, no_mutation=explicit, ambiguous=not explicit)
        if not notification and "result" not in rpc:
            raise McpError("MISSING_RESULT", "JSON-RPC response has no result", ambiguous=True)
        if notification and "result" not in rpc and "error" not in rpc:
            return rpc
        if method == "initialize":
            result = rpc.get("result")
            if not isinstance(result, dict):
                raise McpError("MALFORMED_INIT_RESULT", "initialize result is not an object", ambiguous=True)
            self.proto = str(result.get("protocolVersion") or PROTO)
        return rpc

    def execute_python(self, content: str, timeout_s: int) -> dict[str, Any]:
        self.conn.timeout = timeout_s
        t0 = time.monotonic_ns()
        http_start_utc = core.utc_now()
        rpc = self._rpc("tools/call", {"name": "call_tool", "arguments": {
            "toolset_name": _TOOLSET, "tool_name": "execute_python",
            "arguments": {"script": {"language": "Python", "content": content}}}})
        http_end_utc = core.utc_now()
        duration_ms = round((time.monotonic_ns() - t0) / 1e6, 3)
        result = rpc.get("result")
        if not isinstance(result, dict):
            raise McpError("MISSING_RESULT", "tools/call result missing or not an object", ambiguous=True)
        content_list = result.get("content")
        if "isError" not in result:
            structured = result.get("structuredContent")
            # MCP leaves isError optional (default false); UE 5.9 omits it on success
            # while returning structuredContent. Keep fail-closed for bare envelopes.
            if not (isinstance(structured, dict) and "returnValue" in structured
                    and isinstance(content_list, list) and content_list):
                raise McpError("MISSING_IS_ERROR", "tools/call result missing boolean isError", ambiguous=True)
            is_error_flag = False
        else:
            if not isinstance(result.get("isError"), bool):
                raise McpError("MISSING_IS_ERROR", "tools/call result missing boolean isError", ambiguous=True)
            is_error_flag = result["isError"]
        if not isinstance(content_list, list) or not content_list:
            raise McpError("MISSING_CONTENT", "tools/call result content missing", ambiguous=True)
        texts = [c.get("text") for c in content_list if isinstance(c, dict) and c.get("type") == "text"]
        text = "\n".join(t for t in texts if isinstance(t, str))
        if not text.strip():
            raise McpError("MISSING_CONTENT_TEXT", "tools/call result has no text content", ambiguous=True)
        rv = None
        parsed = None
        try:
            parsed = json.loads(text)
        except Exception:
            raise McpError("MALFORMED_TOOL_CONTENT", "tool content text is not expected JSON", ambiguous=True)
        if not isinstance(parsed, dict) or "returnValue" not in parsed:
            raise McpError("MISSING_RETURN_VALUE", "tool content JSON has no returnValue", ambiguous=True)
        rv = parsed["returnValue"]
        structured = result.get("structuredContent")
        if "structuredContent" in result:
            if not isinstance(structured, dict) or "returnValue" not in structured:
                raise McpError("MALFORMED_STRUCTURED_CONTENT", "structuredContent has no returnValue", ambiguous=True)
            # Compare JSON values without Python's bool/int equality coercion.
            canonical = lambda obj: json.dumps(obj, sort_keys=True, ensure_ascii=False)
            if canonical(structured["returnValue"]) != canonical(rv):
                raise McpError("CONFLICTING_TOOL_CONTENT", "text and structured returnValue disagree", ambiguous=True)
        is_error = bool(is_error_flag)
        nested = _nest_errors(parsed)
        if isinstance(structured, dict):
            nested.extend(_nest_errors(structured, "$structured"))
        if nested and not is_error:
            is_error = True
        return {
            "is_error": is_error,
            "content_text": text,
            "return_value": rv,
            "rpc_error": None,
            "nested_errors": nested,
            "explicit_rejection": bool(is_error),
            "no_mutation": bool(is_error and core.parse_retry_rejection(True, text)),
            "ambiguous_transport": bool(nested),
            "duration_ms": duration_ms,
            "t0_mono_ns": t0,
            "t1_mono_ns": time.monotonic_ns(),
            "http_start_utc": http_start_utc,
            "http_end_utc": http_end_utc,
        }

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


def _quarantine_dir(locks_root: str, host: str, port: int, project_identity: str) -> str:
    return os.path.join(os.path.abspath(locks_root), "instances",
                        core.instance_key(host, int(port), project_identity), "quarantine")


def quarantine_scope(scope: str, locks_root: str, *, host: str = "127.0.0.1", port: int = 8000,
                     project_identity: str = "default", reason: str = "", agent: str = "",
                     extra: dict[str, Any] | None = None) -> str:
    """Persist an ambiguous-write marker for this instance and overlapping scopes."""
    scope_norm = core.normalize_scope(scope)
    qdir = _quarantine_dir(locks_root, host, port, project_identity)
    os.makedirs(qdir, exist_ok=True)
    marker_id = uuid.uuid4().hex
    marker = os.path.join(qdir, marker_id + ".json")
    record = {
        "marker_id": marker_id, "scope": scope_norm, "canonical_scope": core.canonical_scope(scope_norm),
        "host": host, "port": int(port), "project_identity": project_identity, "agent": agent,
        "reason": reason, "utc": core.utc_now(), "instance_key": core.instance_key(host, int(port), project_identity),
        "requires_reconciliation": True,
    }
    if extra:
        record["details"] = extra
    core.atomic_write_json(marker, record)
    return marker


def find_quarantine(scope: str, locks_root: str, *, host: str = "127.0.0.1", port: int = 8000,
                    project_identity: str = "default") -> list[dict[str, Any]]:
    """Return overlapping quarantine markers; unreadable pools fail closed."""
    qdir = _quarantine_dir(locks_root, host, port, project_identity)
    hits: list[dict[str, Any]] = []
    if not os.path.exists(qdir):
        return hits
    if not os.path.isdir(qdir):
        return [{"path": qdir, "reason": "unreadable_quarantine_pool"}]
    try:
        names = os.listdir(qdir)
    except OSError:
        return [{"path": qdir, "reason": "unreadable_quarantine_pool"}]
    canon = core.canonical_scope(scope)
    for name in names:
        p = os.path.join(qdir, name)
        try:
            with open(p, "r", encoding="utf-8") as handle:
                doc = json.load(handle)
            other = str(doc.get("canonical_scope") or "")
        except Exception:
            hits.append({"path": p, "reason": "unreadable_quarantine_marker"})
            continue
        # An unknown editor operation may touch shared state, not just its declared scope.
        hits.append({**doc, "path": p})
    return hits


def clear_quarantine(locks_root: str, scope: str, proof: dict[str, Any], *, host: str = "127.0.0.1",
                     port: int = 8000, project_identity: str = "default", reason: str = "") -> dict[str, Any]:
    """Explicitly clear overlapping quarantine markers only with external proof."""
    check = core.validate_reconciliation_proof(proof)
    if not check["ok"]:
        return {"ok": False, "errors": check["errors"]}
    hits = find_quarantine(scope, locks_root, host=host, port=port, project_identity=project_identity)
    ids = sorted(h["marker_id"] for h in hits if isinstance(h.get("marker_id"), str))
    if len(ids) != len(hits):
        return {"ok": False, "errors": ["unreadable_quarantine_marker"]}
    expected = {"instance_key": core.instance_key(host, int(port), project_identity), "marker_ids": ids}
    import datetime
    try:
        newest = max((datetime.datetime.fromisoformat(h["utc"].replace("Z", "+00:00")).timestamp()
                      for h in hits), default=0.0)
    except (KeyError, ValueError, TypeError, AttributeError):
        return {"ok": False, "errors": ["invalid_marker_timestamp"]}
    check = core.validate_reconciliation_proof(proof, expected=expected, not_before_epoch=newest)
    if not check["ok"]:
        return {"ok": False, "errors": check["errors"]}
    cleared = []
    for hit in hits:
        try:
            os.remove(hit["path"])
            cleared.append(hit["path"])
        except OSError as exc:
            return {"ok": False, "errors": [f"remove_failed:{type(exc).__name__}"], "cleared": cleared}
    return {"ok": True, "cleared": cleared, "reason": reason}


def run(*, root: str, port: int, config: str, agent: str, scope: str, script: str | None = None,
        code: str | None = None, timeout_s: int = 120, locks_root: str | None = None,
        limits: dict[str, dict[str, Any]] | None = None, host: str = "127.0.0.1",
        max_retries: int = 3, project_identity: str = "default",
        retry_deadline_s: float | None = None) -> int:
    """Execute a Python script against UE MCP under external locks and caps.

    Quarantines the instance/scope on ambiguous transport/protocol/nested errors
    (including timeouts) and blocks new writes until explicit reconciliation.
    """
    limits = normalize_limits(limits, DEFAULT_LIMITS)
    if config not in limits:
        raise ValueError("BAD_CONFIG")
    cap = limits[config]
    if int(port) not in cap["ports"]:
        raise ValueError("BAD_PORT_FOR_CONFIG")
    scope = core.normalize_scope(scope)
    content = code if code is not None else open(script, "r", encoding="utf-8-sig").read()
    lock_root = os.path.abspath(locks_root or core.shared_locks_root())
    log_path = os.path.join(root, "logs", config, agent, core.utc_now().replace(":", "").replace("-", "") + "_" + str(os.getpid()) + ".json")
    t_all = time.monotonic()
    rec: dict[str, Any] = {
        "utc_start": core.utc_now(), "port": int(port), "host": host, "config": config, "agent": agent,
        "scope": scope, "project_identity": project_identity,
        "script_path": script, "script_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        "script_chars": len(content), "pid": os.getpid(), "status": "START", "attempts": [],
        "locks": [], "wait_ms": 0, "events": [{"event": "start", "utc": core.utc_now(),
                                               "mono_ms": round((time.monotonic() - t_all) * 1000, 3)}],
    }

    def save_log() -> None:
        rec["duration_ms"] = round((time.monotonic() - t_all) * 1000, 3)
        core.atomic_write_json(log_path, rec)

    save_log()

    def finish(status: str, rc: int, extra: dict[str, Any] | None = None) -> int:
        rec["status"] = status
        rec["utc_end"] = core.utc_now()
        if extra:
            rec.update(extra)
        save_log()
        out: dict[str, Any] = {"status": status, "attempts": len(rec["attempts"]),
                               "wait_ms": rec["wait_ms"], "duration_ms": rec["duration_ms"],
                               "log": log_path}
        last = rec.get("_last")
        if status == "OK" and isinstance(last, dict) and last.get("return_value") is not None:
            out["result"] = last["return_value"]
        else:
            out["error_head"] = str(extra.get("error") if extra else rec.get("error") or rec.get("errors") or "")[:2500]
        rec.pop("_last", None)
        save_log()
        print(json.dumps(out, ensure_ascii=False))
        return rc

    hits = [tok for tok in FORBIDDEN if tok in content]
    if hits:
        rec["errors"] = ["forbidden tokens: " + ", ".join(hits)]
        return finish("REJECTED_STATIC_GUARD", 2)
    scope_violations = scope_guard_violations(content, scope)
    if scope_violations:
        rec["errors"] = ["out-of-scope save targets: " + ", ".join(scope_violations)]
        return finish("REJECTED_SCOPE_GUARD", 2)

    q_hits = find_quarantine(scope, lock_root, host=host, port=int(port), project_identity=project_identity)
    if q_hits:
        rec["quarantine"] = q_hits
        rec["error"] = "QUARANTINED_SCOPE_OR_INSTANCE_REQUIRES_RECONCILIATION"
        return finish("QUARANTINED", 1)

    last: dict[str, Any] | None = None
    cli = None
    ambiguous = False
    error_kind = None
    explicit_rejection = False
    no_mutation = False
    try:
        with core.writer_lease(lock_root, port=int(port), config=config,
                               owner=f"{config}:{agent}:{os.getpid()}",
                               scope=scope, global_max=int(cap["global"]),
                               port_max=int(cap["ports"][int(port)]), timeout_s=120.0,
                               host=host, project_identity=project_identity) as lease:
            acquire_utc = core.utc_now()
            rec.update(wait_ms=lease["wait_ms"], locks=lease["locks"],
                       lease_start_utc=acquire_utc, internal_lease_start_utc=lease.get("lease_start_utc"))
            rec["events"].append({"event": "acquire", "utc": acquire_utc,
                                  "mono_ms": round((time.monotonic() - t_all) * 1000, 3)})
            save_log()
            # A queued writer may have passed the first check before another
            # writer quarantined the editor. Recheck after acquiring the lease.
            q_hits = find_quarantine(scope, lock_root, host=host, port=int(port), project_identity=project_identity)
            if q_hits:
                rec["quarantine"] = q_hits
                return finish("QUARANTINED", 1, {"error": "QUARANTINED_AFTER_WAIT"})
            t_lease = time.monotonic()
            retry_deadline = t_lease + (float(retry_deadline_s) if retry_deadline_s is not None else min(30.0, float(timeout_s)))
            init_exc: McpError | None = None
            try:
                cli = Mcp(host, int(port), timeout_s, "c09-lock-" + config + "-" + agent)
            except McpError as exc:
                init_exc = exc
            for attempt in range(1, max_retries + 1):
                t_http = time.monotonic()
                if init_exc is not None:
                    exc = init_exc
                    init_exc = None
                    r = {
                        "is_error": True, "content_text": exc.message, "return_value": None,
                        "rpc_error": exc.message if exc.kind == "MCP_RPC_ERROR" else None,
                        "nested_errors": [], "explicit_rejection": exc.explicit_rejection,
                        "no_mutation": exc.no_mutation, "ambiguous_transport": exc.ambiguous,
                        "error_kind": exc.kind, "http_status": exc.http_status,
                        "http_start_utc": core.utc_now(), "http_end_utc": core.utc_now(),
                        "http_mono_ms": round((time.monotonic() - t_http) * 1000, 3),
                        "duration_ms": round((time.monotonic() - t_http) * 1000, 3),
                    }
                else:
                    try:
                        r = cli.execute_python(content, timeout_s)
                        r["http_start_utc"] = r.get("http_start_utc") or core.utc_now()
                        r["http_end_utc"] = r.get("http_end_utc") or core.utc_now()
                        r["http_mono_ms"] = round((time.monotonic() - t_http) * 1000, 3)
                        r["explicit_rejection"] = bool(r.get("explicit_rejection"))
                        r["no_mutation"] = bool(r.get("no_mutation"))
                        r["ambiguous_transport"] = bool(r.get("ambiguous_transport"))
                    except McpError as exc:
                        r = {
                            "is_error": True, "content_text": exc.message, "return_value": None,
                            "rpc_error": exc.message if exc.kind == "MCP_RPC_ERROR" else None,
                            "nested_errors": [], "explicit_rejection": exc.explicit_rejection,
                            "no_mutation": exc.no_mutation, "ambiguous_transport": exc.ambiguous,
                            "error_kind": exc.kind, "http_status": exc.http_status,
                            "http_start_utc": core.utc_now(), "http_end_utc": core.utc_now(),
                            "http_mono_ms": round((time.monotonic() - t_http) * 1000, 3),
                            "duration_ms": round((time.monotonic() - t_http) * 1000, 3),
                        }
                decision = core.retry_decision(attempt, max_retries, r.get("is_error"), r.get("content_text"))
                explicit_slow = bool(decision["slow_task_rejected"] and r.get("explicit_rejection") and r.get("no_mutation"))
                within_deadline = time.monotonic() < retry_deadline
                rec["attempts"].append({
                    "attempt": attempt, "utc": core.utc_now(), "is_error": r.get("is_error"),
                    "explicit_rejection": r.get("explicit_rejection"),
                    "no_mutation": r.get("no_mutation"),
                    "ambiguous_transport": r.get("ambiguous_transport"),
                    "nested_errors": r.get("nested_errors"),
                    "error_kind": r.get("error_kind"),
                    "http_start_utc": r.get("http_start_utc"), "http_end_utc": r.get("http_end_utc"),
                    "http_mono_ms": r.get("http_mono_ms"),
                    "slow_task_rejected": explicit_slow,
                    "content_head": (r.get("content_text") or "")[:500],
                    "rpc_error": r.get("rpc_error"),
                })
                rec["events"].append({"event": "http", "attempt": attempt,
                                      "utc_start": r.get("http_start_utc"), "utc_end": r.get("http_end_utc"),
                                      "mono_ms": r.get("http_mono_ms")})
                last = r
                if r.get("ambiguous_transport") or r.get("nested_errors") or (
                        r.get("is_error") and not r.get("no_mutation")):
                    ambiguous = True
                if r.get("explicit_rejection") and not r.get("ambiguous_transport"):
                    explicit_rejection = True
                if r.get("no_mutation"):
                    no_mutation = True
                if r.get("error_kind"):
                    error_kind = r.get("error_kind")
                if r.get("is_error"):
                    rec.setdefault("error", (r.get("content_text") or "")[:1000])
                if decision["retry"] and explicit_slow and within_deadline and not ambiguous:
                    rec["events"].append({"event": "retry", "attempt": attempt, "remaining_s": round(retry_deadline - time.monotonic(), 3)})
                    save_log()
                    time.sleep(min(0.25, max(0.0, retry_deadline - time.monotonic())))
                    continue
                if decision["retry"] and explicit_slow and not within_deadline and not ambiguous:
                    rec["events"].append({"event": "retry_deadline_exhausted", "attempt": attempt})
                break
            if ambiguous:
                rec["quarantine_marker"] = quarantine_scope(
                    scope, lock_root, host=host, port=int(port), project_identity=project_identity,
                    agent=agent, reason=error_kind or "ambiguous_transport_or_nested_error",
                    extra={"log": log_path, "session_attempts": len(rec["attempts"])})
                save_log()
            rec["events"].append({"event": "release_pending", "utc": core.utc_now(),
                                  "mono_ms": round((time.monotonic() - t_all) * 1000, 3)})
        rec["lease_end_utc"] = core.utc_now()
        rec["events"].append({"event": "release", "utc": rec["lease_end_utc"],
                              "mono_ms": round((time.monotonic() - t_all) * 1000, 3)})
        save_log()
    except core.LockTimeout as exc:
        rec["error"] = type(exc).__name__ + ": " + str(exc)[:500]
        return finish("WRAPPER_ERROR", 1)
    except Exception as exc:
        rec["error"] = type(exc).__name__ + ": " + str(exc)[:500]
        return finish("WRAPPER_ERROR", 1)
    finally:
        if cli is not None:
            cli.close()

    rec["_last"] = last
    if last is None:
        rec["error"] = rec.get("error") or "NO_ATTEMPT"
        return finish("WRAPPER_ERROR", 1)
    rec["is_error"] = last.get("is_error")
    rec["content_text"] = last.get("content_text")
    rec["return_value"] = last.get("return_value")
    rec["engine_duration_ms"] = last.get("duration_ms")
    rec["ambiguous_transport"] = ambiguous
    rec["explicit_rejection"] = explicit_rejection
    rec["no_mutation"] = no_mutation
    rec["error_kind"] = error_kind or last.get("error_kind")
    if ambiguous:
        return finish("RECONCILIATION_REQUIRED", 1)
    if last.get("is_error"):
        return finish("ERROR", 1)
    return finish("OK", 0)


def main(argv: list[str] | None = None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description="C09 scope-locked UE MCP wrapper")
    parser.add_argument("--root", required=True); parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--config", default="C09"); parser.add_argument("--agent", required=True)
    parser.add_argument("--scope", required=True); parser.add_argument("--script"); parser.add_argument("--code")
    parser.add_argument("--timeout", type=int, default=180); parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--project-identity", default="default")
    args = parser.parse_args(argv)
    if not args.script and args.code is None:
        parser.error("--script or --code is required")
    return run(root=args.root, port=args.port, config=args.config, agent=args.agent, scope=args.scope,
               script=args.script, code=args.code, timeout_s=args.timeout, host=args.host,
               project_identity=args.project_identity)


if __name__ == "__main__":
    sys.exit(main())
