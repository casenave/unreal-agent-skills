"""Core orchestration primitives: DAG, scope locks, writer caps, retry, metrics.

All paths/scopes are data. Credentials and host paths are supplied through a
config file or environment variables; nothing here embeds secrets or user paths.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import platform
import re
import time
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterable

DONE_STATUSES = {"done", "passed", "succeeded", "ok", "complete", "completed"}
FAILED_STATUSES = {"failed", "error", "timeout_interrupted", "blocked", "cancelled"}
DISPATCHABLE_STATUSES = {"pending", "ready", "queued"}
MAX_AGENTS_HARD = 4
MAX_WRITERS_HARD = 2
REQUIRED_MANIFEST_KEYS = ("status", "assets", "dependencies", "placement", "bindings", "tests", "blockers")

_VAR_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
_SCOPE_RE = re.compile(r"^/Game/[A-Za-z0-9_./-]+$")


class ConfigError(ValueError):
    pass


class SnapshotError(ConfigError):
    """Snapshot/path safety failure; callers must fail closed."""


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


def append_jsonl(path: str | os.PathLike[str], event: dict[str, Any]) -> None:
    path = os.fspath(path)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(event, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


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


def load_config(path: str | os.PathLike[str], env: dict[str, str] | None = None,
                base_dir: str | None = None) -> dict[str, Any]:
    abs_path = os.path.abspath(os.fspath(path))
    with open(abs_path, "r", encoding="utf-8") as handle:
        raw = json.load(handle)
    cfg = expand_vars(raw, env)
    if not isinstance(cfg, dict):
        raise ConfigError("config must be a JSON object")
    base = os.path.abspath(base_dir or os.path.dirname(abs_path))
    # Make local filesystem paths absolute relative to the config file.
    for key in ("root", "project_content", "shared_root"):
        if isinstance(cfg.get(key), str) and cfg[key] and not os.path.isabs(cfg[key]):
            cfg[key] = os.path.abspath(os.path.join(base, cfg[key]))
    ue = cfg.get("ue")
    if isinstance(ue, dict) and isinstance(ue.get("project_file"), str) and ue["project_file"]:
        if not os.path.isabs(ue["project_file"]):
            ue["project_file"] = os.path.abspath(os.path.join(base, ue["project_file"]))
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


def canonical_scope(scope: str) -> str:
    """Case-insensitive canonical scope used for locking/alias checks."""
    return normalize_scope(scope).casefold()


def scope_contains(scope: str, package_path: str) -> bool:
    """True when package_path is the scope or a descendant package path."""
    s = canonical_scope(scope)
    p = str(package_path).split(".")[0].rstrip("/").casefold()
    return p == s or p.startswith(s + "/")


def scopes_overlap(a: str, b: str) -> bool:
    ca, cb = canonical_scope(a), canonical_scope(b)
    return ca == cb or ca.startswith(cb + "/") or cb.startswith(ca + "/")


def lane_for_package(scopes: dict[str, str], package_path: str) -> str | None:
    for lane, scope in scopes.items():
        if scope_contains(scope, package_path):
            return lane
    return None


def _is_link_like(path: str) -> bool:
    try:
        if os.path.islink(path):
            return True
        isjunction = getattr(os.path, "isjunction", None)
        if isjunction is not None and isjunction(path):
            return True
    except OSError:
        # An unreadable path is unsafe; fail closed.
        return True
    return False


def _contained(root: str, target: str) -> bool:
    root_n = os.path.normcase(os.path.realpath(os.path.abspath(root)))
    target_n = os.path.normcase(os.path.realpath(os.path.abspath(target)))
    try:
        return os.path.commonpath([root_n, target_n]) == root_n
    except ValueError:
        return False


def _lexical_contained(root: str, target: str) -> bool:
    root_n = os.path.normcase(os.path.abspath(root))
    target_n = os.path.normcase(os.path.abspath(target))
    try:
        return os.path.commonpath([root_n, target_n]) == root_n
    except ValueError:
        return False


def _reject_link_chain(root: str, target: str, *, include_root: bool = True) -> None:
    root_abs = os.path.abspath(root)
    target_abs = os.path.abspath(target)
    if not _lexical_contained(root_abs, target_abs):
        raise ConfigError("path escapes root")
    if include_root and _is_link_like(root_abs):
        raise SnapshotError(f"junction/symlink at root rejected: {root_abs}")
    rel = os.path.relpath(target_abs, root_abs)
    current = root_abs
    if rel != ".":
        for part in rel.split(os.sep):
            current = os.path.join(current, part)
            if _is_link_like(current):
                raise SnapshotError(f"junction/symlink inside root rejected: {current}")
    if not _contained(root_abs, target_abs):
        raise SnapshotError("path resolves outside root through junction/symlink")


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
    if not _lexical_contained(content, target):
        raise ConfigError("package escapes project Content")
    if _is_link_like(target):
        raise SnapshotError(f"junction/symlink at target rejected: {target}")
    if os.path.exists(content) or _is_link_like(content):
        _reject_link_chain(content, target, include_root=True)
    elif not _contained(content, target):
        raise SnapshotError("path resolves outside project Content through junction/symlink")
    return target


def scope_physical_dir(project_content: str, scope: str) -> str:
    package = normalize_scope(scope)
    content = os.path.abspath(project_content)
    base = os.path.abspath(os.path.join(content, package[len("/Game/"):].replace("/", os.sep)))
    if not _lexical_contained(content, base):
        raise ConfigError("scope escapes project Content")
    # Reject a scope root that is itself a junction/symlink before realpath containment.
    if _is_link_like(base):
        raise SnapshotError(f"junction/symlink at scope root rejected: {base}")
    if os.path.exists(content) or _is_link_like(content):
        _reject_link_chain(content, base, include_root=True)
    elif not _contained(content, base):
        raise SnapshotError("scope resolves outside project Content through junction/symlink")
    return base


def hash_file(path: str | os.PathLike[str]) -> str:
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as handle:
            for block in iter(lambda: handle.read(1048576), b""):
                digest.update(block)
    except OSError as exc:
        raise SnapshotError(f"hash read failed: {path}: {type(exc).__name__}") from exc
    return digest.hexdigest()


def snapshot_tree(base: str | os.PathLike[str], skip_dirs: set[str] | None = None) -> dict[str, str]:
    """Hash a directory tree; fail closed on links/junctions or read errors."""
    base = os.path.abspath(os.fspath(base))
    out: dict[str, str] = {}
    if _is_link_like(base):
        raise SnapshotError(f"junction/symlink at snapshot root rejected: {base}")
    if not os.path.exists(base):
        return out
    if not os.path.isdir(base):
        raise SnapshotError(f"snapshot root is not a directory: {base}")
    skip = set(skip_dirs or ())
    for dp, dn, fn in os.walk(base, followlinks=False, onerror=lambda e: (_ for _ in ()).throw(SnapshotError(str(e)))):
        for d in list(dn):
            p = os.path.join(dp, d)
            if _is_link_like(p):
                raise SnapshotError(f"junction/symlink in tree rejected: {p}")
        dn[:] = [d for d in dn if d not in skip]
        for name in fn:
            p = os.path.join(dp, name)
            if _is_link_like(p):
                raise SnapshotError(f"junction/symlink in tree rejected: {p}")
            if dp == base and name in skip:
                continue
            out[os.path.relpath(p, base).replace("\\", "/")] = hash_file(p)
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

    Fails closed on link/junction traversal or OSError; never silently skips a
    file and treats it as unchanged.
    """
    base = scope_physical_dir(project_content, scope)
    found: dict[str, str] = {}
    if not os.path.exists(base):
        return found
    if not os.path.isdir(base):
        raise SnapshotError(f"scope root is not a directory: {base}")
    for dp, dn, fn in os.walk(base, followlinks=False, onerror=lambda e: (_ for _ in ()).throw(SnapshotError(str(e)))):
        for d in list(dn):
            p = os.path.join(dp, d)
            if _is_link_like(p):
                raise SnapshotError(f"junction/symlink in scope rejected: {p}")
        for name in fn:
            p = os.path.join(dp, name)
            if _is_link_like(p):
                raise SnapshotError(f"junction/symlink in scope rejected: {p}")
            found[os.path.relpath(p, base).replace("\\", "/")] = hash_file(p)
    return found


def scope_mutated(project_content: str, scope: str, before: dict[str, str]) -> bool:
    return scan_scope_files(project_content, scope) != before


def validate_reconciliation_proof(proof: Any, *, expected: dict[str, Any] | None = None,
                                  not_before_epoch: float | None = None) -> dict[str, Any]:
    """Validate the external reconciliation contract.

    Offline code cannot prove that no session/worker is still alive or that
    editor memory is not dirty. A proof must be supplied by an external
    reconciler and must explicitly assert all three facts.
    """
    if not isinstance(proof, dict):
        return {"ok": False, "errors": ["proof_missing_or_not_object"],
                "reason": "external_reconciliation_proof_required"}
    errors = []
    if proof.get("external") is not True:
        errors.append("external_not_true")
    if proof.get("dirty_memory") is not False:
        errors.append("dirty_memory_not_false")
    if proof.get("workers_absent") is not True:
        errors.append("workers_not_proven_absent")
    if proof.get("operations_in_flight") is not False:
        errors.append("operations_in_flight_not_false")
    if not isinstance(proof.get("verified_by"), str) or not proof["verified_by"].strip():
        errors.append("verified_by_missing")
    try:
        verified = _dt.datetime.fromisoformat(proof["verified_utc"].replace("Z", "+00:00"))
        if verified.tzinfo is None:
            raise ValueError("timezone required")
        epoch = verified.timestamp()
        if not_before_epoch is not None and epoch + 0.001 < not_before_epoch:  # timestamp precision/clock granularity
            errors.append("proof_predates_incident")
        if epoch > time.time() + 5:
            errors.append("proof_in_future")
    except (KeyError, AttributeError, TypeError, ValueError, OverflowError):
        errors.append("verified_utc_invalid")
    if expected is not None:
        for key, value in expected.items():
            if key not in proof or proof[key] != value:
                errors.append("proof_identity_mismatch:" + key)
    return {"ok": not errors, "errors": errors,
            "reason": "external_reconciliation_ok" if not errors else "external_reconciliation_proof_invalid"}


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


def _manifest_asset_paths(assets: Any) -> tuple[list[str], list[str]]:
    if not isinstance(assets, list):
        return [], ["assets_not_list"]
    out: list[str] = []
    errors: list[str] = []
    for item in assets:
        if isinstance(item, str) and item.strip():
            out.append(item.split(".")[0].rstrip("/"))
        elif isinstance(item, dict):
            raw = item.get("path") or item.get("asset") or item.get("package")
            if isinstance(raw, str) and raw.strip():
                out.append(raw.split(".")[0].rstrip("/"))
            else:
                errors.append("asset_entry_missing_path")
        else:
            errors.append("asset_entry_bad_type")
    return out, errors


def validate_agent_manifest(path: str | os.PathLike[str], *,
                            required_keys: Iterable[str] = REQUIRED_MANIFEST_KEYS,
                            expected_run_id: str | None = None,
                            expected_task: str | None = None,
                            expected_session_id: str | None = None,
                            expected_assets: Iterable[str] | None = None,
                            expected_scopes: Iterable[str] | None = None,
                            allow_partial: bool = False,
                            stale_before: float | None = None,
                            external_validation: dict[str, Any] | str | None = None,
                            require_external_validation: bool = False) -> dict[str, Any]:
    """Strict barrier validation of an agent result manifest.

    Refuses FAIL/BLOCKED/unknown/stale manifests, type errors, identity/asset/
    scope mismatch and missing external native readback. Offline checks only
    validate the external report contract; they never claim to query Unreal.
    """
    errors: list[str] = []
    try:
        with open(path, "r", encoding="utf-8") as handle:
            doc = json.load(handle)
    except Exception as exc:
        return {"ok": False, "errors": [f"unreadable:{type(exc).__name__}"], "status": None}
    if not isinstance(doc, dict):
        return {"ok": False, "errors": ["not_object"], "status": None}
    required = list(required_keys)
    missing = sorted(set(required) - set(doc))
    if missing:
        errors.append("missing_keys:" + ",".join(missing))
    expected_types = {
        "status": str, "assets": list, "dependencies": list, "placement": dict,
        "bindings": dict, "tests": list, "blockers": list,
        "run_id": str, "task": str, "agent": str, "session_id": str,
        "scope": str, "scopes": list, "waiver": str,
    }
    for key, typ in expected_types.items():
        if key in doc and not isinstance(doc[key], typ):
            errors.append(f"bad_type:{key}")
    status = str(doc.get("status") or "").upper()
    if status == "PASS":
        pass
    elif status == "PARTIAL":
        waiver = doc.get("waiver")
        if not (allow_partial is True and isinstance(waiver, str) and waiver.strip()):
            errors.append("partial_without_explicit_waiver")
    else:
        errors.append(f"terminal_status_refused:{status or 'UNKNOWN'}")
    # Identity fields are mandatory at the barrier.
    run_id = doc.get("run_id")
    task_name = doc.get("task") or doc.get("agent")
    session_id = doc.get("session_id")
    if not isinstance(run_id, str) or not run_id.strip():
        errors.append("missing_run_identity")
    if not isinstance(task_name, str) or not task_name.strip():
        errors.append("missing_task_identity")
    if not isinstance(session_id, str) or not session_id.strip():
        errors.append("missing_session_identity")
    if expected_run_id is not None and run_id != expected_run_id:
        errors.append("run_identity_mismatch")
    if expected_task is not None and task_name != expected_task:
        errors.append("task_identity_mismatch")
    if expected_session_id is not None and session_id != expected_session_id:
        errors.append("session_identity_mismatch")
    scopes: list[str] = []
    if "scopes" in doc:
        if isinstance(doc["scopes"], list) and all(isinstance(x, str) for x in doc["scopes"]) and doc["scopes"]:
            try:
                scopes = [normalize_scope(x) for x in doc["scopes"]]
            except ConfigError:
                errors.append("invalid_scope")
        else:
            errors.append("invalid_scopes")
    elif "scope" in doc and isinstance(doc["scope"], str):
        try:
            scopes = [normalize_scope(doc["scope"])]
        except ConfigError:
            errors.append("invalid_scope")
    else:
        errors.append("missing_scope_identity")
    if expected_scopes is not None and scopes:
        exp = {canonical_scope(x) for x in expected_scopes}
        if {canonical_scope(x) for x in scopes} != exp:
            errors.append("scope_mismatch")
    assets, asset_errors = _manifest_asset_paths(doc.get("assets"))
    errors.extend(asset_errors)
    if expected_assets is not None:
        exp_assets = {str(a).split(".")[0].rstrip("/") for a in expected_assets}
        if set(assets) != exp_assets:
            errors.append("asset_set_mismatch")
    if stale_before is not None:
        try:
            if os.path.getmtime(path) <= float(stale_before):
                errors.append("stale_manifest_mtime")
        except OSError:
            errors.append("manifest_stat_failed")
    report = external_validation
    if isinstance(report, str):
        try:
            with open(report, "r", encoding="utf-8") as handle:
                report = json.load(handle)
        except Exception as exc:
            errors.append(f"external_validation_unreadable:{type(exc).__name__}")
            report = None
    if report is not None:
        if not isinstance(report, dict):
            errors.append("external_validation_not_object")
        else:
            if report.get("ok") is not True:
                errors.append("external_validation_not_ok")
            if report.get("external") is not True:
                errors.append("external_validation_not_external")
            if isinstance(report.get("manifest_sha256"), str):
                try:
                    if report["manifest_sha256"] != hash_file(path):
                        errors.append("stale_manifest_hash")
                except SnapshotError:
                    errors.append("manifest_hash_failed")
            v_assets = report.get("assets")
            if not isinstance(v_assets, dict):
                errors.append("external_validation_assets_missing")
            else:
                for asset in assets:
                    row = v_assets.get(asset)
                    if not isinstance(row, dict):
                        errors.append(f"external_validation_asset_missing:{asset}")
                        continue
                    if row.get("exists") is not True:
                        errors.append(f"asset_exists_failed:{asset}")
                    if row.get("load_ok") is not True:
                        errors.append(f"asset_load_failed:{asset}")
                    if not isinstance(row.get("sha256"), str) or not row["sha256"]:
                        errors.append(f"asset_hash_missing:{asset}")
                    if row.get("compile_ok") is not True and row.get("compile_not_applicable") is not True:
                        errors.append(f"asset_compile_failed:{asset}")
    elif require_external_validation:
        errors.append("external_validation_required")
    return {"ok": not errors, "errors": errors, "status": status,
            "missing": missing, "assets": assets, "scopes": scopes,
            "run_id": run_id, "task": task_name, "session_id": session_id}


def task_write_scopes(task: dict[str, Any]) -> list[str]:
    """Return normalized write scopes for a task; raises on unknown/malformed scope."""
    explicit = task.get("write_scopes")
    single = task.get("write_scope")
    if explicit is not None and single is not None:
        raise ConfigError("use either write_scope or write_scopes, not both")
    if explicit is not None:
        if not isinstance(explicit, list):
            raise ConfigError("write_scopes must be a list")
        scopes = [normalize_scope(s) for s in explicit]
    elif single is not None:
        scopes = [normalize_scope(single)]
    else:
        scopes = []
    if not scopes:
        if task.get("read_only") is not True:
            raise ConfigError("task write scope is unknown; declare write_scope(s) or read_only:true")
    elif task.get("read_only") is True:
        raise ConfigError("read_only task cannot declare write scopes")
    return scopes


def validate_dag(dag: dict[str, Any]) -> dict[str, Any]:
    """Validate dependency graph, concurrency limits, explicit read-only and scope locks."""
    errors: list[str] = []
    if not isinstance(dag, dict):
        return {"ok": False, "errors": ["dag_not_object"]}
    limits = dag.get("limits") or {}
    agents = limits.get("max_parallel_agents")
    writers = limits.get("max_parallel_writers")
    if isinstance(agents, bool) or not isinstance(agents, int) or agents < 1 or agents > MAX_AGENTS_HARD:
        errors.append("max_parallel_agents must be 1..4")
    if isinstance(writers, bool) or not isinstance(writers, int) or writers < 1 or writers > MAX_WRITERS_HARD:
        errors.append("max_parallel_writers must be 1..2")
    tasks = dag.get("tasks")
    if not isinstance(tasks, dict) or not tasks:
        errors.append("tasks must be a non-empty object")
        return {"ok": False, "errors": errors}
    lock_scopes: list[str] = []
    for s in ((dag.get("locks") or {}).get("scope_locks") or []):
        try:
            lock_scopes.append(normalize_scope(s))
        except ConfigError as exc:
            errors.append(f"invalid lock scope: {exc}")
    writer_entries: list[tuple[str, str]] = []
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
        try:
            scopes = task_write_scopes(task)
        except ConfigError as exc:
            errors.append(f"task {name!r}: {exc}")
            scopes = []
        for scope in scopes:
            writer_entries.append((name, scope))
            if not any(scopes_overlap(scope, s) for s in lock_scopes):
                errors.append(f"writer task {name!r} scope has no declared lock")
        agents_map = task.get("agents")
        if agents_map is not None:
            if not isinstance(agents_map, dict) or not agents_map:
                errors.append(f"task {name!r} agents must be a non-empty object")
            else:
                seen_agent_scopes: list[str] = []
                for agent, spec in agents_map.items():
                    if not isinstance(spec, dict):
                        errors.append(f"task {name!r} agent {agent!r} must be an object")
                        continue
                    try:
                        ascopes = task_write_scopes(spec)
                    except ConfigError as exc:
                        errors.append(f"task {name!r} agent {agent!r}: {exc}")
                        continue
                    if not ascopes:
                        errors.append(f"task {name!r} agent {agent!r} needs a write scope")
                    for asc in ascopes:
                        if scopes and not any(scopes_overlap(asc, ts) for ts in scopes):
                            errors.append(f"task {name!r} agent {agent!r} scope is outside task write_scopes")
                        for prev in seen_agent_scopes:
                            if scopes_overlap(asc, prev):
                                errors.append(f"overlapping agent scopes in task {name!r}")
                                break
                        seen_agent_scopes.append(asc)
    for i, (ta, sa) in enumerate(writer_entries):
        for tb, sb in writer_entries[i + 1:]:
            if scopes_overlap(sa, sb):
                errors.append(f"overlapping writer scopes: {ta!r} and {tb!r}")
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
                retries_used: int = 0,
                external_reconciliation: Any = None) -> dict[str, Any]:
    """Permit retry only for an explicit failed task with no mutation AND an
    external proof that no operation/worker/session is still in flight."""
    tasks = dag.get("tasks") or {}
    if task_name not in tasks:
        return {"allowed": False, "reason": "unknown_task"}
    task = tasks[task_name]
    status = str(failed_status).lower()
    if status not in FAILED_STATUSES:
        return {"allowed": False, "reason": "task_not_failed"}
    try:
        scopes = task_write_scopes(task)
    except ConfigError as exc:
        return {"allowed": False, "reason": "unknown_write_scope", "error": str(exc)}
    limit = (dag.get("limits") or {}).get("max_retries_failed_no_mutation", 1)
    if retries_used >= limit:
        return {"allowed": False, "reason": "retry_budget_exhausted"}
    touched = list(mutated_scopes)
    for scope in scopes:
        for s in touched:
            if scopes_overlap(scope, s):
                return {"allowed": False, "reason": "scope_mutated_reconcile_first"}
    proof = validate_reconciliation_proof(external_reconciliation)
    if not proof["ok"]:
        return {"allowed": False, "reason": proof["reason"], "proof_errors": proof["errors"]}
    # Dependencies still have to be complete.
    statuses = effective_statuses(dag, observed)
    for dep in task.get("depends_on") or []:
        if statuses.get(dep) not in DONE_STATUSES:
            return {"allowed": False, "reason": f"dependency_incomplete:{dep}"}
    return {"allowed": True, "reason": "failed_without_mutation_and_reconciled",
            "read_only": not scopes}


def parse_retry_rejection(is_error: bool | None, content_text: str | None) -> bool:
    """Only explicit no-mutation slow-task rejection is safe to retry."""
    text = content_text or ""
    return bool(is_error is True and "Not run:" in text and "slow task" in text and "made no changes" in text)


def retry_decision(attempt: int, max_attempts: int, is_error: bool | None, content_text: str | None) -> dict[str, Any]:
    explicit = parse_retry_rejection(is_error, content_text)
    return {"retry": bool(explicit and attempt < max_attempts), "slow_task_rejected": explicit,
            "next_attempt": attempt + 1 if explicit and attempt < max_attempts else None}


def compute_metrics(per_session: list[dict[str, Any]], supervisor_base: float, supervisor_end: float,
                    budget: float | None = None, journal: list[dict[str, Any]] | None = None,
                    wrapper_logs: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Aggregate unique session costs (max cumulative per session), overlaps and timings."""
    unique: dict[str, dict[str, Any]] = {}
    missing_cost_sessions: list[Any] = []
    for rec in per_session:
        sid = rec.get("session_id")
        if not sid or rec.get("cost") is None:
            missing_cost_sessions.append(sid or rec.get("agent") or "unknown")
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
        "budget_mode": "indicative_precheck_not_hard_cap",
        "supervisor_baseline_usd": round(float(supervisor_base), 8),
        "supervisor_end_usd": round(float(supervisor_end), 8),
        "supervisor_delta_usd": sup_delta,
        "agents_unique_cost_usd": agents_cost,
        "marginal_total_usd": marginal,
        "budget_threshold_reached": bool(budget is not None and marginal >= float(budget)),
        "unique_sessions": [{"session_id": sid, **{k: v for k, v in rec.items() if k != "session_id"}} for sid, rec in sorted(unique.items())],
        "missing_cost_sessions": missing_cost_sessions,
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
        if r["end"] <= r["start"]:
            continue
        events.append((r["start"], 1))
        events.append((r["end"], -1))
    # Half-open intervals: end (-1) sorts before start (+1) at equal time.
    events.sort(key=lambda e: (e[0], e[1]))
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
    """Measure concurrent writer *leases* only.

    Lock wait time, static rejects (never leased) and HTTP request duration are
    excluded. Lease intervals are half-open [start, end); end sorts before start
    at equal timestamps so back-to-back leases never count as overlap.
    """
    intervals: list[tuple[float, float]] = []
    wait_ms = 0.0
    retries = 0
    slow_rejections = 0
    static_rejects = 0
    statuses: dict[str, int] = {}
    for log in wrapper_logs:
        status = str(log.get("status"))
        statuses[status] = statuses.get(status, 0) + 1
        wait_ms += float(log.get("wait_ms") or 0)
        attempts = log.get("attempts") or []
        retries += max(0, len(attempts) - 1)
        slow_rejections += sum(1 for a in attempts if a.get("slow_task_rejected"))
        if status.startswith("REJECTED") or status == "QUARANTINED":
            static_rejects += 1
            continue
        start = log.get("lease_start_utc") or log.get("lock_acquired_utc")
        end = log.get("lease_end_utc") or log.get("lock_released_utc")
        if not start or not end:
            events = log.get("events") or []
            acq = [e.get("utc") for e in events if isinstance(e, dict) and e.get("event") == "acquire" and e.get("utc")]
            rel = [e.get("utc") for e in events if isinstance(e, dict) and e.get("event") == "release" and e.get("utc")]
            start = acq[0] if acq else None
            end = rel[-1] if rel else None
        try:
            if start and end:
                a, b = _parse_utc(start), _parse_utc(end)
                if b > a:
                    intervals.append((a, b))
        except Exception:
            pass
    events: list[tuple[float, int]] = []
    for a, b in intervals:
        events.append((a, 1))
        events.append((b, -1))
    events.sort(key=lambda e: (e[0], e[1]))
    active = peak = 0
    for _, d in events:
        active += d
        peak = max(peak, active)
    return {"calls": len(wrapper_logs), "status_counts": statuses,
            "lease_interval_union_s": round(_union(intervals), 3),
            "lease_intervals": len(intervals),
            "observed_max_concurrent_writers": peak,
            "lock_wait_ms_total": round(wait_ms, 3),
            "retry_extra_total": retries,
            "slow_task_rejections": slow_rejections,
            "static_or_quarantined_rejects": static_rejects}


def _union(intervals: list[tuple[float, float]]) -> float:
    total = 0.0
    end = None
    for a, b in sorted(intervals):
        if end is None or a >= end:
            total += b - a
            end = b
        elif b > end:
            total += b - end
            end = b
    return max(0.0, total)


def process_identity() -> str:
    """Best-effort PID + process creation identity for lock owner records."""
    pid = os.getpid()
    created = None
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes
            handle = ctypes.windll.kernel32.GetCurrentProcess()
            ft_created = wintypes.FILETIME()
            ft_exit = wintypes.FILETIME()
            ft_kernel = wintypes.FILETIME()
            ft_user = wintypes.FILETIME()
            if ctypes.windll.kernel32.GetProcessTimes(handle, ctypes.byref(ft_created), ctypes.byref(ft_exit),
                                                       ctypes.byref(ft_kernel), ctypes.byref(ft_user)):
                created = (ft_created.dwHighDateTime << 32) | ft_created.dwLowDateTime
        elif os.path.isfile("/proc/self/stat"):
            with open("/proc/self/stat", "r", encoding="utf-8") as handle:
                fields = handle.read().split()
            created = fields[21] if len(fields) > 21 else None
    except Exception:
        created = None
    return f"{pid}:{platform.node()}:{created}" if created is not None else f"{pid}:{platform.node()}"


@contextmanager
def acquired_dir_lock(lock_dir: str | os.PathLike[str], owner: str, timeout_s: float = 30.0,
                      poll_s: float = 0.01, owner_token: str | None = None):
    """Cross-process exclusive lock using atomic mkdir + owner.json.

    Stale locks are never removed automatically; release only succeeds when the
    unique owner token matches.
    """
    path = os.fspath(lock_dir)
    token = owner_token or uuid.uuid4().hex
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
        atomic_write_json(os.path.join(path, "owner.json"), {
            "owner": owner, "owner_token": token, "pid": os.getpid(),
            "process_identity": process_identity(), "acquired_utc": utc_now(),
        })
        yield path
    finally:
        try:
            owner_file = os.path.join(path, "owner.json")
            remove = False
            if os.path.isfile(owner_file):
                try:
                    with open(owner_file, "r", encoding="utf-8") as handle:
                        current = json.load(handle)
                    if current.get("owner") == owner and current.get("owner_token") == token:
                        os.remove(owner_file)
                        remove = True
                except (OSError, ValueError):
                    remove = False
            if remove:
                os.rmdir(path)
        except FileNotFoundError:
            pass
        except OSError:
            pass


def shared_locks_root() -> str:
    """Host/user-wide lock pool, independent of campaign directories."""
    return os.path.join(tempfile.gettempdir(), "unreal-agent-skills-locks")


def instance_key(host: str = "127.0.0.1", port: int = 8000, project_identity: str = "default") -> str:
    """Stable lock namespace for one editor instance, independent of run/config."""
    proj = os.path.normcase(os.path.realpath(project_identity)) if project_identity and project_identity != "default" else "default"
    hostname = str(host).strip().lower()
    if hostname in ("localhost", "::1", "[::1]", "127.0.0.1"):
        hostname = "loopback"
    raw = f"{hostname}:{int(port)}:{proj}"
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", raw)[-100:]
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]
    return f"{safe}_{digest}"


def _scope_lock_key(scope: str) -> str:
    return hashlib.sha256(canonical_scope(scope).encode("utf-8")).hexdigest()[:24]


def _active_scope_conflict(scope_pool: str, canonical: str, poll_s: float, deadline: float) -> None:
    """Wait until no active scope lock overlaps (equal, parent or child)."""
    while True:
        conflict = None
        if os.path.isdir(scope_pool):
            for name in os.listdir(scope_pool):
                entry = os.path.join(scope_pool, name)
                meta_path = os.path.join(entry, "meta.json")
                try:
                    with open(meta_path, "r", encoding="utf-8") as handle:
                        meta = json.load(handle)
                    other = str(meta.get("canonical_scope") or "")
                except Exception:
                    conflict = entry
                    break
                if other and (canonical == other or canonical.startswith(other + "/") or other.startswith(canonical + "/")):
                    conflict = entry
                    break
        if conflict is None:
            return
        if time.monotonic() >= deadline:
            raise LockTimeout(f"SCOPE_LOCK_TIMEOUT:{conflict}")
        time.sleep(poll_s)


@contextmanager
def writer_lease(lock_root: str | os.PathLike[str], *, port: int, config: str, owner: str,
                 scope: str, global_max: int = 2, port_max: int = 2, timeout_s: float = 120.0,
                 poll_s: float = 0.01, host: str = "127.0.0.1",
                 project_identity: str = "default"):
    """Acquire exclusive normalized/physical scope + shared port/global slots.

    Locks live under an instance namespace derived from host/port/project
    identity (not run root or config name), so campaigns sharing one editor
    serialize against each other. Parent/child and case-alias scopes conflict.
    """
    if global_max < 1 or port_max < 1:
        raise ValueError("writer caps must be positive")
    scope = normalize_scope(scope)
    canon = canonical_scope(scope)
    token_suffix = uuid.uuid4().hex
    lock_owner = f"{owner}:{token_suffix}"
    base = os.path.join(os.fspath(lock_root), "instances",
                        instance_key(host, int(port), project_identity))
    scope_pool = os.path.join(base, "scope_locks")
    gate_path = os.path.join(base, "scope_gate")
    os.makedirs(scope_pool, exist_ok=True)
    acquired: list[tuple[str, str]] = []
    stack: list[Any] = []
    t0 = time.monotonic()
    deadline = t0 + timeout_s
    try:
        scope_entry = os.path.join(scope_pool, _scope_lock_key(scope))
        while True:
            with acquired_dir_lock(gate_path, lock_owner, timeout_s=max(0.0, deadline - time.monotonic()),
                                   poll_s=poll_s, owner_token=token_suffix + "-gate"):
                _active_scope_conflict(scope_pool, canon, poll_s, deadline)
                try:
                    os.mkdir(scope_entry)
                except FileExistsError:
                    pass
                else:
                    atomic_write_json(os.path.join(scope_entry, "meta.json"), {
                        "scope": scope, "canonical_scope": canon, "owner": lock_owner,
                        "pid": os.getpid(), "process_identity": process_identity(),
                        "acquired_utc": utc_now(),
                    })
                    acquired.append(("scope", scope_entry))
                    break
            if time.monotonic() >= deadline:
                raise LockTimeout(f"SCOPE_LOCK_TIMEOUT:{scope_entry}")
            time.sleep(poll_s)
        for kind, count, prefix in (("port", port_max, f"port_{int(port)}_slot_"), ("global", global_max, "global_slot_")):
            got = None
            while got is None:
                for i in range(count):
                    slot = os.path.join(base, prefix + str(i))
                    cm = acquired_dir_lock(slot, lock_owner, timeout_s=0.0, poll_s=poll_s,
                                           owner_token=f"{token_suffix}-{kind}-{i}")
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
        yield {"scope": scope, "wait_ms": round((time.monotonic() - t0) * 1000, 3),
               "locks": [k for k, _ in acquired], "owner": lock_owner,
               "lease_start_utc": utc_now()}
    finally:
        for cm in reversed(stack):
            try:
                cm.__exit__(None, None, None)
            except Exception:
                pass
        if any(k == "scope" for k, _ in acquired):
            try:
                entry = next(p for k, p in acquired if k == "scope")
                meta_path = os.path.join(entry, "meta.json")
                remove = False
                if os.path.isfile(meta_path):
                    with open(meta_path, "r", encoding="utf-8") as handle:
                        meta = json.load(handle)
                    if meta.get("owner") == lock_owner:
                        os.remove(meta_path)
                        remove = True
                if remove:
                    os.rmdir(entry)
            except Exception:
                pass


def summarize_results(per_agent: list[dict[str, Any]]) -> dict[str, Any]:
    """Validate the required report keys and aggregate verdicts without trusting status."""
    required = set(REQUIRED_MANIFEST_KEYS)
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
