"""Core orchestration primitives: DAG, scope locks, writer caps, retry, metrics.

All paths/scopes are data. Credentials and host paths are supplied through a
config file or environment variables; nothing here embeds secrets or user paths.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterable

DONE_STATUSES = {"done", "passed", "succeeded", "ok", "complete", "completed"}
FAILED_STATUSES = {"failed", "error", "timeout_interrupted", "blocked", "cancelled"}
DISPATCHABLE_STATUSES = {"pending", "ready", "queued"}
MAX_AGENTS_HARD = 4
MAX_WRITERS_HARD = 2

_VAR_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
_SCOPE_RE = re.compile(r"^/Game/[A-Za-z0-9_./-]+$")


class ConfigError(ValueError):
    pass


class LockTimeout(TimeoutError):
    pass


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def atomic_write_json(path: str | os.PathLike[str], obj: Any) -> None:
    path = os.fspath(path)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = f"{path}.tmp.{os.getpid()}.{time.monotonic_ns()}"
    with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(obj, handle, ensure_ascii=False, indent=2)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)


def expand_vars(value: Any, env: dict[str, str] | None = None) -> Any:
    """Recursively expand ${ENV_VAR}; fail closed on missing variables."""
    env = os.environ if env is None else env

    def one(text: str) -> str:
        def repl(match: re.Match[str]) -> str:
            name = match.group(1)
            if name not in env or env[name] == "":
                raise ConfigError(f"missing environment variable: {name}")
            return env[name]
        return _VAR_RE.sub(repl, text)

    if isinstance(value, str):
        return one(value)
    if isinstance(value, list):
        return [expand_vars(v, env) for v in value]
    if isinstance(value, dict):
        return {k: expand_vars(v, env) for k, v in value.items()}
    return value


def load_config(path: str | os.PathLike[str], env: dict[str, str] | None = None) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as handle:
        raw = json.load(handle)
    cfg = expand_vars(raw, env)
    if not isinstance(cfg, dict):
        raise ConfigError("config must be a JSON object")
    return cfg


def normalize_scope(scope: str) -> str:
    if not isinstance(scope, str) or not scope:
        raise ConfigError("scope must be a non-empty string")
    if "\\" in scope or ".." in scope or "//" in scope:
        raise ConfigError(f"invalid scope: {scope!r}")
    scope = scope.rstrip("/")
    if not _SCOPE_RE.fullmatch(scope) or scope == "/Game":
        raise ConfigError(f"invalid Unreal package scope: {scope!r}")
    return scope


def scope_contains(scope: str, package_path: str) -> bool:
    """True when package_path is the scope or a descendant package path."""
    s = normalize_scope(scope)
    p = str(package_path).split(".")[0].rstrip("/")
    return p == s or p.startswith(s + "/")


def lane_for_package(scopes: dict[str, str], package_path: str) -> str | None:
    for lane, scope in scopes.items():
        if scope_contains(scope, package_path):
            return lane
    return None


def physical_path_for_package(project_content: str, package_path: str, extension: str = ".uasset") -> str:
    raw = str(package_path)
    if not raw.startswith("/Game/") or ".." in raw or "\\" in raw:
        raise ConfigError(f"invalid package path: {raw!r}")
    tail = raw.rsplit("/", 1)[-1]
    package = raw.rsplit(".", 1)[0] if "." in tail else raw
    package = normalize_scope(package)
    rel = package[len("/Game/"):].replace("/", os.sep)
    content = os.path.abspath(project_content)
    target = os.path.abspath(os.path.join(content, rel + extension))
    if os.path.commonpath([content, target]) != content:
        raise ConfigError("package escapes project Content")
    return target


def hash_file(path: str | os.PathLike[str]) -> str:
    import hashlib
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1048576), b""):
            digest.update(block)
    return digest.hexdigest()


def snapshot_tree(base: str | os.PathLike[str], skip_dirs: set[str] | None = None) -> dict[str, str]:
    """Hash a directory tree without following junctions/symlinks."""
    base = os.path.abspath(os.fspath(base))
    out: dict[str, str] = {}
    if not os.path.isdir(base):
        return out
    skip = set(skip_dirs or ())
    for dp, dn, fn in os.walk(base, followlinks=False):
        dn[:] = [d for d in dn if d not in skip and not os.path.isjunction(os.path.join(dp, d))]
        for name in fn:
            p = os.path.join(dp, name)
            if os.path.islink(p):
                continue
            try:
                out[os.path.relpath(p, base).replace("\\", "/")] = hash_file(p)
            except OSError:
                pass
    return out


def diff_hash_snapshots(before: dict[str, str], after: dict[str, str], allowed_prefixes: Iterable[str] = ()) -> dict[str, Any]:
    """Report added/modified/deleted paths; additions under allowed prefixes are expected."""
    allowed = tuple(str(p).replace("\\", "/").rstrip("/") + "/" for p in allowed_prefixes)
    modified = sorted(k for k in before.keys() & after.keys() if before[k] != after[k])
    deleted = sorted(before.keys() - after.keys())
    added_all = sorted(after.keys() - before.keys())
    added_allowed = [k for k in added_all if any(k.startswith(p) for p in allowed)]
    added_unexpected = [k for k in added_all if k not in set(added_allowed)]
    return {"ok": not modified and not deleted and not added_unexpected, "modified": modified, "deleted": deleted,
            "added_allowed": added_allowed, "added_unexpected": added_unexpected}


def scan_scope_files(project_content: str, scope: str) -> dict[str, str]:
    """Return existing files under a package scope mapped to SHA-256 (read-only).

    Hashing instead of comparing size alone detects same-size rewrites during a
    failed/interrupted task before a retry is allowed.
    """
    package = normalize_scope(scope)
    base = os.path.abspath(os.path.join(project_content, package[len("/Game/"):].replace("/", os.sep)))
    found: dict[str, str] = {}
    if not os.path.isdir(base):
        return found
    for dp, dn, fn in os.walk(base, followlinks=False):
        dn[:] = [d for d in dn if not os.path.isjunction(os.path.join(dp, d))]
        for name in fn:
            if os.path.islink(os.path.join(dp, name)):
                continue
            p = os.path.join(dp, name)
            try:
                found[os.path.relpath(p, base).replace("\\", "/")] = hash_file(p)
            except OSError:
                pass
    return found


def scope_mutated(project_content: str, scope: str, before: dict[str, str]) -> bool:
    return scan_scope_files(project_content, scope) != before


def validate_result_manifest(path: str | os.PathLike[str], required_keys: Iterable[str]) -> dict[str, Any]:
    """Validate a saved agent result JSON manifest before a barrier accepts it."""
    required = set(required_keys)
    try:
        with open(path, "r", encoding="utf-8") as handle:
            doc = json.load(handle)
    except Exception as exc:
        return {"ok": False, "missing": sorted(required), "error": type(exc).__name__}
    if not isinstance(doc, dict):
        return {"ok": False, "missing": sorted(required), "error": "not_object"}
    missing = sorted(required - set(doc))
    return {"ok": not missing, "missing": missing, "error": None if not missing else "missing_keys",
            "status": doc.get("status")}


def validate_dag(dag: dict[str, Any]) -> dict[str, Any]:
    """Validate dependency graph, concurrency limits and scope-lock coverage."""
    errors: list[str] = []
    if not isinstance(dag, dict):
        return {"ok": False, "errors": ["dag_not_object"]}
    limits = dag.get("limits") or {}
    agents = limits.get("max_parallel_agents")
    writers = limits.get("max_parallel_writers")
    if not isinstance(agents, int) or agents < 1 or agents > MAX_AGENTS_HARD:
        errors.append("max_parallel_agents must be 1..4")
    if not isinstance(writers, int) or writers < 1 or writers > MAX_WRITERS_HARD:
        errors.append("max_parallel_writers must be 1..2")
    tasks = dag.get("tasks")
    if not isinstance(tasks, dict) or not tasks:
        errors.append("tasks must be a non-empty object")
        return {"ok": False, "errors": errors}
    for name, task in tasks.items():
        if not isinstance(task, dict):
            errors.append(f"task {name!r} is not an object")
            continue
        deps = task.get("depends_on") or []
        if not isinstance(deps, list):
            errors.append(f"task {name!r} depends_on must be a list")
            continue
        for dep in deps:
            if dep not in tasks:
                errors.append(f"task {name!r} depends on missing task {dep!r}")
            if dep == name:
                errors.append(f"task {name!r} depends on itself")
        if task.get("write_scope") is not None:
            try:
                normalize_scope(task["write_scope"])
            except ConfigError as exc:
                errors.append(f"task {name!r}: {exc}")
    # Cycle detection (Kahn)
    indeg = {n: sum(1 for d in (t.get("depends_on") or []) if d in tasks) for n, t in tasks.items() if isinstance(t, dict)}
    adj: dict[str, list[str]] = {n: [] for n in indeg}
    for n, t in tasks.items():
        if not isinstance(t, dict):
            continue
        for d in t.get("depends_on") or []:
            if d in adj:
                adj[d].append(n)
    queue = sorted(n for n, v in indeg.items() if v == 0)
    seen = 0
    while queue:
        n = queue.pop(0)
        seen += 1
        for nxt in adj.get(n, []):
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                queue.append(nxt)
    if seen != len(indeg):
        errors.append("dependency cycle detected")
    # Writer tasks must be covered by a declared scope lock, and scopes disjoint.
    lock_scopes = {normalize_scope(s) for s in ((dag.get("locks") or {}).get("scope_locks") or []) if _safe_scope(s)}
    seen_scopes: dict[str, str] = {}
    for name, task in tasks.items():
        if not isinstance(task, dict) or not task.get("write_scope"):
            continue
        scope = normalize_scope(task["write_scope"])
        if not any(scope == s or scope.startswith(s + "/") or s.startswith(scope + "/") for s in lock_scopes):
            errors.append(f"writer task {name!r} scope has no declared lock")
        for other_name, other in seen_scopes.items():
            if scope == other or scope.startswith(other + "/") or other.startswith(scope + "/"):
                errors.append(f"overlapping writer scopes: {name!r} and {other_name!r}")
        seen_scopes[name] = scope
    return {"ok": not errors, "errors": errors}


def _safe_scope(value: Any) -> bool:
    try:
        normalize_scope(value)
        return True
    except ConfigError:
        return False


def topological_order(dag: dict[str, Any]) -> list[str]:
    tasks = dag.get("tasks") or {}
    indeg = {n: sum(1 for d in (t.get("depends_on") or []) if d in tasks) for n, t in tasks.items()}
    adj: dict[str, list[str]] = {n: [] for n in tasks}
    for n, t in tasks.items():
        for d in t.get("depends_on") or []:
            if d in adj:
                adj[d].append(n)
    ready = sorted(n for n, v in indeg.items() if v == 0)
    order: list[str] = []
    while ready:
        n = ready.pop(0)
        order.append(n)
        for nxt in adj[n]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                ready.append(nxt)
                ready.sort()
    if len(order) != len(tasks):
        raise ConfigError("dependency cycle")
    return order


def effective_statuses(dag: dict[str, Any], observed: dict[str, str] | None = None) -> dict[str, str]:
    statuses = {}
    for name, task in (dag.get("tasks") or {}).items():
        statuses[name] = str((observed or {}).get(name) or task.get("status") or "pending").lower()
    return statuses


def ready_tasks(dag: dict[str, Any], observed: dict[str, str] | None = None) -> list[str]:
    statuses = effective_statuses(dag, observed)
    tasks = dag.get("tasks") or {}
    out = []
    for name, task in tasks.items():
        if statuses.get(name) not in DISPATCHABLE_STATUSES:
            continue
        deps = task.get("depends_on") or []
        if all(statuses.get(d) in DONE_STATUSES for d in deps):
            out.append(name)
    return sorted(out)


def plan_resume(dag: dict[str, Any], task_name: str, failed_status: str,
                mutated_scopes: Iterable[str] = (), observed: dict[str, str] | None = None,
                retries_used: int = 0) -> dict[str, Any]:
    """Permit retry only for an explicit failed task whose write scope is untouched."""
    tasks = dag.get("tasks") or {}
    if task_name not in tasks:
        return {"allowed": False, "reason": "unknown_task"}
    task = tasks[task_name]
    status = str(failed_status).lower()
    if status not in FAILED_STATUSES:
        return {"allowed": False, "reason": "task_not_failed"}
    limit = (dag.get("limits") or {}).get("max_retries_failed_no_mutation", 1)
    if retries_used >= limit:
        return {"allowed": False, "reason": "retry_budget_exhausted"}
    scope = task.get("write_scope")
    if scope:
        touched = set(mutated_scopes)
        if any(scope == s or scope.startswith(s.rstrip("/") + "/") or s.startswith(scope.rstrip("/") + "/") for s in touched):
            return {"allowed": False, "reason": "scope_mutated_reconcile_first"}
    # Dependencies still have to be complete.
    statuses = effective_statuses(dag, observed)
    for dep in task.get("depends_on") or []:
        if statuses.get(dep) not in DONE_STATUSES:
            return {"allowed": False, "reason": f"dependency_incomplete:{dep}"}
    return {"allowed": True, "reason": "failed_without_mutation"}


def parse_retry_rejection(is_error: bool | None, content_text: str | None) -> bool:
    """Only explicit no-mutation slow-task rejection is safe to retry."""
    text = content_text or ""
    return bool(is_error is True and "Not run:" in text and "slow task" in text and "made no changes" in text)


def retry_decision(attempt: int, max_attempts: int, is_error: bool | None, content_text: str | None) -> dict[str, Any]:
    explicit = parse_retry_rejection(is_error, content_text)
    return {"retry": bool(explicit and attempt < max_attempts), "slow_task_rejected": explicit, "next_attempt": attempt + 1 if explicit and attempt < max_attempts else None}


def compute_metrics(per_session: list[dict[str, Any]], supervisor_base: float, supervisor_end: float,
                    budget: float | None = None, journal: list[dict[str, Any]] | None = None,
                    wrapper_logs: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Aggregate unique session costs (one row per session id), overlaps and timings."""
    unique: dict[str, dict[str, Any]] = {}
    for rec in per_session:
        sid = rec.get("session_id")
        if not sid or rec.get("cost") is None:
            continue
        previous = unique.get(sid)
        merged = {**previous, **rec} if previous else dict(rec)
        # Continuation rows may report cumulative cost for the same session.
        # Keep the highest observed cost and preserve earliest start/latest end.
        merged["cost"] = max(float(previous["cost"]) if previous else 0.0, float(rec["cost"]))
        for key, chooser in (("start", min), ("end", max)):
            vals = [v for v in ((previous or {}).get(key), rec.get(key)) if v is not None]
            if vals:
                merged[key] = chooser(vals)
        unique[sid] = merged
    agents_cost = round(sum(float(r["cost"]) for r in unique.values()), 8)
    sup_delta = round(float(supervisor_end) - float(supervisor_base), 8)
    marginal = round(sup_delta + agents_cost, 8)
    timed = [r for r in unique.values() if r.get("start") is not None and r.get("end") is not None]
    overlaps = session_overlaps(timed)
    active_total = round(sum(max(0.0, float(r["end"]) - float(r["start"])) for r in timed), 3)
    active_max = round(max([max(0.0, float(r["end"]) - float(r["start"])) for r in timed] or [0.0]), 3)
    writers = writer_concurrency(wrapper_logs or [])
    phases: dict[str, float] = {}
    for ev in journal or []:
        if ev.get("event") == "phase" and ev.get("name") and ev.get("duration_s") is not None:
            phases[str(ev["name"])] = round(float(ev["duration_s"]), 3)
    out = {
        "budget_usd": budget,
        "supervisor_baseline_usd": round(float(supervisor_base), 8),
        "supervisor_end_usd": round(float(supervisor_end), 8),
        "supervisor_delta_usd": sup_delta,
        "agents_unique_cost_usd": agents_cost,
        "marginal_total_usd": marginal,
        "budget_threshold_reached": bool(budget is not None and marginal >= float(budget)),
        "unique_sessions": [{"session_id": sid, **{k: v for k, v in rec.items() if k != "session_id"}} for sid, rec in sorted(unique.items())],
        "session_overlaps": overlaps,
        "agent_active_wall_total_s": active_total,
        "agent_active_wall_max_s": active_max,
        "writer_concurrency": writers,
        "phase_timings_s": phases,
    }
    return out


def session_overlaps(sessions: list[dict[str, Any]]) -> dict[str, Any]:
    rows = []
    for s in sessions:
        try:
            rows.append({**s, "start": float(s["start"]), "end": float(s["end"])})
        except (KeyError, TypeError, ValueError):
            continue
    rows.sort(key=lambda r: r["start"])
    events: list[tuple[float, int]] = []
    for r in rows:
        events.append((r["start"], 1))
        events.append((r["end"], -1))
    events.sort(key=lambda e: (e[0], -e[1]))  # start before end at equal time
    active = peak = 0
    for _, delta in events:
        active += delta
        peak = max(peak, active)
    pairs = []
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            ov = min(a["end"], b["end"]) - max(a["start"], b["start"])
            if ov > 0:
                pairs.append({"a": a.get("session_id") or a.get("agent"), "b": b.get("session_id") or b.get("agent"), "overlap_s": round(ov, 3)})
    return {"max_overlap_agents": peak, "pairwise": pairs}


def _parse_utc(value: str) -> float:
    text = str(value).replace("Z", "+00:00")
    return _dt.datetime.fromisoformat(text).timestamp()


def writer_concurrency(wrapper_logs: list[dict[str, Any]]) -> dict[str, Any]:
    intervals = []
    wait_ms = 0.0
    retries = 0
    slow_rejections = 0
    statuses: dict[str, int] = {}
    for log in wrapper_logs:
        status = str(log.get("status"))
        statuses[status] = statuses.get(status, 0) + 1
        wait_ms += float(log.get("wait_ms") or 0)
        attempts = log.get("attempts") or []
        retries += max(0, len(attempts) - 1)
        slow_rejections += sum(1 for a in attempts if a.get("slow_task_rejected"))
        try:
            intervals.append((_parse_utc(log["utc_start"]), _parse_utc(log["utc_end"])))
        except Exception:
            pass
    events: list[tuple[float, int]] = []
    for a, b in intervals:
        events.append((a, 1)); events.append((b, -1))
    events.sort(key=lambda e: (e[0], -e[1]))
    active = peak = 0
    for _, d in events:
        active += d; peak = max(peak, active)
    return {"calls": len(wrapper_logs), "status_counts": statuses, "engine_interval_union_s": round(_union(intervals), 3),
            "observed_max_concurrent_writers": peak, "lock_wait_ms_total": round(wait_ms, 3), "retry_extra_total": retries,
            "slow_task_rejections": slow_rejections}


def _union(intervals: list[tuple[float, float]]) -> float:
    total = 0.0; end = None
    for a, b in sorted(intervals):
        if end is None or a > end:
            total += b - a; end = b
        elif b > end:
            total += b - end; end = b
    return max(0.0, total)


@contextmanager
def acquired_dir_lock(lock_dir: str | os.PathLike[str], owner: str, timeout_s: float = 30.0, poll_s: float = 0.01):
    """Cross-process exclusive lock using atomic mkdir + owner.json."""
    path = os.fspath(lock_dir)
    deadline = time.monotonic() + timeout_s
    os.makedirs(os.path.dirname(path), exist_ok=True)
    while True:
        try:
            os.mkdir(path)
            break
        except FileExistsError:
            if time.monotonic() >= deadline:
                raise LockTimeout(f"EXTERNAL_LOCK_TIMEOUT:{path}")
            time.sleep(poll_s)
    try:
        atomic_write_json(os.path.join(path, "owner.json"), {"owner": owner, "pid": os.getpid(), "acquired_utc": utc_now()})
        yield path
    finally:
        try:
            owner_file = os.path.join(path, "owner.json")
            if os.path.isfile(owner_file):
                with open(owner_file, "r", encoding="utf-8") as handle:
                    current = json.load(handle)
                if current.get("owner") == owner:
                    os.remove(owner_file)
            os.rmdir(path)
        except FileNotFoundError:
            pass
        except OSError:
            pass


@contextmanager
def writer_lease(lock_root: str | os.PathLike[str], *, port: int, config: str, owner: str,
                 scope: str, global_max: int = 2, port_max: int = 2, timeout_s: float = 120.0,
                 poll_s: float = 0.01):
    """Acquire exclusive scope + port + global slots; enforces shared writer cap."""
    if global_max < 1 or port_max < 1:
        raise ValueError("writer caps must be positive")
    scope = normalize_scope(scope)
    base = os.path.join(os.fspath(lock_root), config)
    scope_key = re.sub(r"[^A-Za-z0-9_.-]", "_", scope.strip("/"))[-80:]
    acquired: list[tuple[str, str]] = []
    stack: list[Any] = []
    t0 = time.monotonic()
    deadline = t0 + timeout_s
    try:
        scope_cm = acquired_dir_lock(os.path.join(base, "scope_" + scope_key), owner, timeout_s, poll_s)
        scope_path = scope_cm.__enter__()
        stack.append(scope_cm)
        acquired.append(("scope", scope_path))
        for kind, count, prefix in (("port", port_max, f"port_{port}_slot_"), ("global", global_max, "global_slot_")):
            got = None
            while got is None:
                for i in range(count):
                    slot = os.path.join(base, prefix + str(i))
                    cm = acquired_dir_lock(slot, owner, timeout_s=0.0, poll_s=poll_s)
                    try:
                        path = cm.__enter__()
                    except LockTimeout:
                        continue
                    stack.append(cm)
                    got = (slot, path)
                    break
                if got is None:
                    if time.monotonic() >= deadline:
                        raise LockTimeout(f"WRITER_{kind.upper()}_SLOT_TIMEOUT")
                    time.sleep(poll_s)
            acquired.append((kind, got[0]))
        yield {"scope": scope, "wait_ms": round((time.monotonic() - t0) * 1000, 3), "locks": [k for k, _ in acquired]}
    finally:
        for cm in reversed(stack):
            try:
                cm.__exit__(None, None, None)
            except Exception:
                pass


def summarize_results(per_agent: list[dict[str, Any]]) -> dict[str, Any]:
    """Validate the required report keys and aggregate verdicts without trusting status."""
    required = {"status", "assets", "dependencies", "placement", "bindings", "tests", "blockers"}
    rows = []
    for rec in per_agent:
        doc = rec.get("result") or {}
        if isinstance(doc, str):
            try:
                doc = json.loads(doc)
            except Exception:
                doc = {}
        missing = sorted(required - set(doc)) if isinstance(doc, dict) else sorted(required)
        status = str((doc.get("status") if isinstance(doc, dict) else rec.get("status")) or "UNKNOWN").upper()
        rows.append({"agent": rec.get("agent"), "session_id": rec.get("session_id"), "status": status,
                     "schema_ok": not missing, "missing_keys": missing, "assets": len(doc.get("assets") or []) if isinstance(doc, dict) else 0,
                     "blockers": doc.get("blockers") if isinstance(doc, dict) else None})
    return {"all_schema_ok": all(r["schema_ok"] for r in rows), "statuses": rows}
