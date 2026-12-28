"""Host-side MICRO watchdog, telemetry and single-batch edit wrapper.

No Unreal import or network dependency. Enforcement is cooperative at atomic
batch boundaries only: an in-flight callback is never interrupted, and the
deadline is never claimed to be a hard process/editor kill. Callbacks receive
no engine access from this module; callers record observed MCP/token/cost
counters explicitly. Unknown counters stay None and are listed as unavailable.

Scope and persistence are fail-closed:
- Baseline is deep-copied. Rollback requires a True return, an independent
  readback and an explicit verifier or exact equality for snapshot-safe data.
- Save requires an explicit True verified result. Exceptions, false or
  ambiguous results reconcile without rollback or retry because persistence
  may be partial; memory and disk states are reported separately.
- Ambiguous/unmarked mutation failures never trigger rollback until external
  quiescence/reconciliation; only explicitly definite failures roll back.
- Guarded dispatch maps exact package targets (including maps) to callables
  and rejects out-of-scope targets before invoking anything. Plain Python
  callbacks cannot be sandboxed and are reported as advisory, not enforced.
"""
from contextlib import contextmanager
import copy
import math
import time

MODE_DEFAULTS = {
    "MICRO": {"target_s": 45.0, "stop_s": 60.0},
    "FAST": {"target_s": 120.0, "stop_s": 300.0},
    "STANDARD": {"target_s": 600.0, "stop_s": 900.0},
    "INDUSTRIAL": {"target_s": None, "stop_s": None},
}
ENFORCEMENT = "cooperative_atomic_batch_boundaries_not_hard_interrupt"


class CooperativeStop(RuntimeError):
    """Raised before admitting new work after the cooperative deadline."""

    def __init__(self, reason, label):
        super().__init__("Cooperative stop before batch: " + str(label))
        self.reason = reason
        self.label = label


class ScopeViolation(ValueError):
    """Exact-package scope guard rejected a plan or dispatch target."""


class DefiniteMutationError(RuntimeError):
    """Mutation was verified not to apply; safe to attempt verified rollback."""

    ambiguous = False
    definite_failure = True
    no_mutation = True


class AmbiguousMutationError(RuntimeError):
    """Mutation outcome is unknown (for example ambiguous transport failure)."""

    ambiguous = True


def resolve_mode(mode="MICRO", budget_s=None):
    if mode not in MODE_DEFAULTS:
        raise ValueError("Unknown execution mode: " + str(mode))
    spec = MODE_DEFAULTS[mode]
    if budget_s is None:
        if spec["stop_s"] is None:
            raise ValueError("INDUSTRIAL requires an explicit budget_s")
        stop_s = spec["stop_s"]
    else:
        if isinstance(budget_s, bool) or not isinstance(budget_s, (int, float)):
            raise ValueError("budget_s must be a positive finite number")
        stop_s = float(budget_s)
        if not math.isfinite(stop_s) or stop_s <= 0:
            raise ValueError("budget_s must be a positive finite number")
    return {
        "mode": mode,
        "target_s": spec["target_s"],
        "stop_s": float(stop_s),
        "hard_deadline": False,
        "enforcement": ENFORCEMENT,
    }


class CooperativeWatchdog:
    """Monotonic deadline; stop admission at batch boundaries, never mid-batch."""

    def __init__(self, budget_s, mode="MICRO", clock=time.monotonic):
        checked = resolve_mode(mode, budget_s)
        self.mode = mode
        self.budget_s = checked["stop_s"]
        self.clock = clock
        self.started_s = clock()
        self.deadline_s = self.started_s + self.budget_s
        self.in_flight = None
        self.stopped = False
        self.deadline_exceeded = False
        self.overrun_s = 0.0
        self.batches_admitted = 0
        self.batches_completed = 0
        self.safety_batches_after_deadline = 0

    def now(self):
        return self.clock()

    def remaining_s(self):
        return max(0.0, self.deadline_s - self.now())

    def admit(self, label, safety=False):
        if not isinstance(label, str) or not label:
            raise ValueError("Batch label must be a non-empty string")
        if self.in_flight is not None:
            raise RuntimeError("A batch is already in flight: " + str(self.in_flight))
        now = self.now()
        if now >= self.deadline_s:
            self.stopped = True
            self.deadline_exceeded = True
            if not safety:
                raise CooperativeStop("deadline", label)
            self.safety_batches_after_deadline += 1
        elif self.stopped and not safety:
            raise CooperativeStop("stopped", label)
        self.in_flight = label
        self.batches_admitted += 1
        return label

    def complete(self, label):
        if self.in_flight != label:
            raise RuntimeError("Completed batch does not match in-flight batch")
        self.in_flight = None
        self.batches_completed += 1
        now = self.now()
        if now >= self.deadline_s:
            self.stopped = True
            self.deadline_exceeded = True
            self.overrun_s = max(self.overrun_s, now - self.deadline_s)
            return True
        return False

    @contextmanager
    def batch(self, label, safety=False):
        self.admit(label, safety=safety)
        try:
            yield
        finally:
            self.complete(label)

    def snapshot(self):
        now = self.now()
        overrun = max(0.0, now - self.deadline_s)
        exceeded = self.deadline_exceeded or now >= self.deadline_s
        return {
            "schema": "UE_WATCHDOG_V1",
            "mode": self.mode,
            "enforcement": ENFORCEMENT,
            "hard_deadline": False,
            "interrupted_in_flight": False,
            "budget_s": round(self.budget_s, 6),
            "elapsed_s": round(max(0.0, now - self.started_s), 6),
            "remaining_s": round(max(0.0, self.deadline_s - now), 6),
            "deadline_exceeded": exceeded,
            "overrun_s": round(max(self.overrun_s, overrun if exceeded else 0.0), 6),
            "stopped": self.stopped or exceeded,
            "in_flight": self.in_flight,
            "batches_admitted": self.batches_admitted,
            "batches_completed": self.batches_completed,
            "safety_batches_after_deadline": self.safety_batches_after_deadline,
        }


class MicroTelemetry:
    """Machine-readable counters; None means unavailable, 0 means measured zero."""

    COUNT_FIELDS = (
        "mcp_attempts", "mcp_successes", "mcp_failures",
        "scripts", "mutations", "explicit_regenerations",
        "implicit_regenerations", "rollbacks",
        "input_tokens", "output_tokens", "reasoning_tokens", "cache_read_tokens",
    )
    COST_FIELDS = ("cost_usd",)
    FIELDS = ("elapsed_s",) + COUNT_FIELDS + COST_FIELDS

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.started_s = clock()
        self.elapsed_s = None
        self.finished = False
        self.values = dict.fromkeys(self.COUNT_FIELDS + self.COST_FIELDS, None)

    def record(self, field, value):
        if self.finished:
            raise RuntimeError("Telemetry already finished")
        if field in self.COUNT_FIELDS:
            if type(value) is not int or value < 0:
                raise ValueError("Counter must be a non-negative integer")
            self.values[field] = value
        elif field in self.COST_FIELDS:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError("Cost must be a non-negative finite number")
            value = float(value)
            if not math.isfinite(value) or value < 0:
                raise ValueError("Cost must be a non-negative finite number")
            self.values[field] = value
        else:
            raise ValueError("Unknown telemetry field: " + str(field))

    def add(self, field, delta=1):
        if self.finished:
            raise RuntimeError("Telemetry already finished")
        if field not in self.COUNT_FIELDS:
            raise ValueError("Can only add to a count field")
        if type(delta) is not int or delta < 0:
            raise ValueError("Counter delta must be a non-negative integer")
        current = self.values[field]
        self.values[field] = delta if current is None else current + delta

    def record_mcp(self, attempts=None, successes=None, failures=None):
        for field, value in (("mcp_attempts", attempts), ("mcp_successes", successes),
                             ("mcp_failures", failures)):
            if value is not None:
                self.record(field, value)

    def record_regeneration(self, explicit=None, implicit=None):
        if explicit is not None:
            self.record("explicit_regenerations", explicit)
        if implicit is not None:
            self.record("implicit_regenerations", implicit)

    def finish(self):
        if not self.finished:
            self.elapsed_s = round(max(0.0, self.clock() - self.started_s), 6)
            self.finished = True

    def to_dict(self):
        elapsed = self.elapsed_s
        if elapsed is None:
            elapsed = round(max(0.0, self.clock() - self.started_s), 6)
        data = {"schema": "UE_MICRO_TELEMETRY_V1", "elapsed_s": elapsed}
        data.update(self.values)
        data["unavailable"] = [field for field in self.FIELDS if data.get(field) is None]
        return data


def _valid_package(path):
    return (isinstance(path, str) and path.startswith("/Game/") and path == path.rstrip("/")
            and "\\" not in path and "//" not in path and ".." not in path.split("/"))


def _package_in(path, allowed):
    path_cf = path.casefold()
    return any(path_cf == item.casefold() or path_cf.startswith(item.casefold() + "/")
               for item in allowed)


def _validate_exact_packages(packages, allowed, field):
    if not isinstance(packages, (list, tuple)) or not packages:
        raise ValueError(field + " must be a non-empty list of exact /Game/ package paths")
    out = []
    for package in packages:
        if not _valid_package(package):
            raise ValueError(field + " must contain exact /Game/ package paths")
        if not _package_in(package, allowed):
            raise ValueError(field + " contains package outside allowed_packages: " + package)
        if not any(package.casefold() == existing.casefold() for existing in out):
            out.append(package)
    return out


class GuardedMicroAdapter:
    """Reject out-of-scope mutation/save dispatch before invoking its action.

    Targets are exact package names (maps included), not folder prefixes. This
    mirrors the C09 scope guard's component-boundary rule and the validation
    toolkit save gate's exact-package/True contract without importing repo-only
    tools. It guards dispatch metadata through this adapter; it is not a
    sandbox for arbitrary Python callbacks that bypass it.
    """

    def __init__(self, allowed_packages, target_packages):
        if (not isinstance(allowed_packages, (list, tuple)) or not allowed_packages
                or not all(_valid_package(p) for p in allowed_packages)):
            raise ValueError("allowed_packages must be a non-empty list of /Game/ package paths")
        self.allowed_packages = tuple(allowed_packages)
        self.target_packages = tuple(_validate_exact_packages(
            target_packages, self.allowed_packages, "target_packages"))

    def _require_target(self, target_package, kind):
        if not _valid_package(target_package):
            raise ScopeViolation(kind + " target must be an exact /Game/ package path")
        if not _package_in(target_package, self.allowed_packages):
            raise ScopeViolation(kind + " target outside allowed_packages: " + target_package)
        if not any(target_package.casefold() == allowed.casefold()
                   for allowed in self.target_packages):
            raise ScopeViolation(kind + " target outside exact target_packages: " + target_package)
        return target_package

    def validate_dispatch(self, kind, actions):
        entries = _normalize_guarded_actions(actions)
        for target_package, _action in entries:
            self._require_target(target_package, kind)
        return entries

    def mutate(self, actions):
        entries = self.validate_dispatch("mutation", actions)
        results = {}
        for target_package, action in entries:
            results[target_package] = action()
        return results

    def save(self, actions):
        entries = self.validate_dispatch("save", actions)
        results = {}
        for target_package, action in entries:
            results[target_package] = action()
        return results


def _normalize_guarded_actions(value):
    if isinstance(value, dict):
        items = list(value.items())
    elif (isinstance(value, tuple) and len(value) == 2
          and isinstance(value[0], str) and callable(value[1])):
        items = [value]
    elif (isinstance(value, (list, tuple)) and value
          and all(isinstance(entry, (list, tuple)) and len(entry) == 2 for entry in value)):
        items = list(value)
    else:
        raise TypeError("Guarded dispatch must be a mapping or sequence of "
                        "(target_package, callable) pairs")
    entries = []
    for target_package, action in items:
        if not isinstance(target_package, str) or not callable(action):
            raise TypeError("Guarded dispatch entries must be (target_package, callable) pairs")
        if any(target_package.casefold() == existing.casefold() for existing, _ in entries):
            raise ScopeViolation("Duplicate dispatch target: " + target_package)
        entries.append((target_package, action))
    if not entries:
        raise ValueError("Guarded dispatch requires at least one target")
    return entries


def _split_handler(handler, name):
    if callable(handler):
        return None, handler
    if isinstance(handler, (dict, list, tuple)):
        return _normalize_guarded_actions(handler), None
    raise TypeError(name + " must be callable (advisory unguarded) or a guarded "
                    "mapping/sequence of exact (target_package, callable) pairs")


def _snapshot_safe(value, seen=None):
    if seen is None:
        seen = set()
    if value is None or isinstance(value, (bool, int, str, bytes)):
        return True
    if isinstance(value, float):
        return math.isfinite(value)
    obj_id = id(value)
    if obj_id in seen:
        return False
    if isinstance(value, (list, tuple, set, frozenset)):
        seen.add(obj_id)
        try:
            return all(_snapshot_safe(item, seen) for item in value)
        finally:
            seen.discard(obj_id)
    if isinstance(value, dict):
        seen.add(obj_id)
        try:
            return all(
                isinstance(key, (str, int, bool, bytes, float, tuple))
                and _snapshot_safe(key, seen) and _snapshot_safe(item, seen)
                for key, item in value.items()
            )
        finally:
            seen.discard(obj_id)
    return False


def _is_definite_mutation_failure(exc):
    if getattr(exc, "ambiguous", False):
        return False
    kind = getattr(exc, "kind", None)
    if isinstance(kind, str) and ("AMBIGUOUS" in kind.upper() or "TIMEOUT" in kind.upper()):
        return False
    if getattr(exc, "definite_failure", False) or getattr(exc, "definite", False):
        return True
    if getattr(exc, "no_mutation", False) or getattr(exc, "explicit_rejection", False):
        return True
    return False


def validate_plan(plan):
    if not isinstance(plan, dict):
        raise TypeError("MICRO plan must be a dictionary")
    target = plan.get("target_package")
    if not _valid_package(target):
        raise ValueError("target_package must be an exact /Game/ package path")
    allowed = plan.get("allowed_packages")
    if not isinstance(allowed, (list, tuple)) or not allowed or not all(_valid_package(p) for p in allowed):
        raise ValueError("allowed_packages must be a non-empty list of /Game/ package paths")
    if not _package_in(target, allowed):
        raise ValueError("target_package is outside allowed_packages")
    raw_targets = plan.get("target_packages")
    if raw_targets is None:
        targets = [target]
    else:
        targets = _validate_exact_packages(raw_targets, allowed, "target_packages")
        if not any(target.casefold() == item.casefold() for item in targets):
            raise ValueError("target_packages must include target_package")
    kind = plan.get("kind", "script")
    if kind not in ("script", "native_batch"):
        raise ValueError("kind must be script or native_batch")
    budget = resolve_mode(plan.get("mode", "MICRO"), plan.get("budget_s"))
    return {
        "target_package": target,
        "target_packages": targets,
        "allowed_packages": list(allowed),
        "kind": kind,
        **budget,
    }


def run_micro_edit(plan, *, capture_baseline, mutate_batch, readback, accept,
                   save_targeted, rollback, preconditions=None,
                   rollback_readback=None, rollback_verifier=None,
                   telemetry=None, clock=time.monotonic):
    """Run one exact identified MICRO edit with one mutation batch and safety.

    Order: baseline (deep-copied before any mutation/regeneration), optional
    preconditions, one mutation batch, readback/reconciliation, acceptance,
    then targeted save only after acceptance, otherwise verified rollback.
    Rollback requires an explicit True return, independent readback and an
    explicit verifier (or exact equality for snapshot-safe baseline data).
    Save requires an explicit True verified result; unverified saves reconcile
    without rollback/retry. Ambiguous/unmarked mutation failures reconcile
    without rollback. Pass mutate_batch/save_targeted as mappings/sequences of
    exact (target_package, callable) pairs for enforced target dispatch; plain
    callables are marked advisory because Python callbacks cannot be sandboxed.
    After the cooperative deadline no new MICRO work is admitted; readback/
    rollback/verified save may finish as safety completion and are reported.
    """
    cfg = validate_plan(plan)
    mutation_entries, _mutation_raw = _split_handler(mutate_batch, "mutate_batch")
    save_entries, _save_raw = _split_handler(save_targeted, "save_targeted")
    adapter = GuardedMicroAdapter(cfg["allowed_packages"], cfg["target_packages"])
    if mutation_entries is not None:
        adapter.validate_dispatch("mutation", mutation_entries)
    if save_entries is not None:
        adapter.validate_dispatch("save", save_entries)
    if mutation_entries is not None and save_entries is not None:
        mutated_targets = {p.casefold() for p, _ in mutation_entries}
        saved_targets = {p.casefold() for p, _ in save_entries}
        if not mutated_targets <= saved_targets:
            raise ScopeViolation("Every mutation target must have a save action")
    unguarded_callbacks = []
    if mutation_entries is None:
        unguarded_callbacks.append("mutate_batch")
    if save_entries is None:
        unguarded_callbacks.append("save_targeted")
    scope_enforced = not unguarded_callbacks
    if rollback_readback is None:
        rollback_readback = readback

    watchdog = CooperativeWatchdog(cfg["stop_s"], mode=cfg["mode"], clock=clock)
    if telemetry is None:
        telemetry = MicroTelemetry(clock=clock)
    elif telemetry.finished:
        raise RuntimeError("Telemetry already finished")
    telemetry.add("mutations", 0)
    telemetry.add("scripts", 0)
    telemetry.add("rollbacks", 0)
    result = {
        "schema": "UE_MICRO_RESULT_V1",
        "mode": cfg["mode"],
        "target_package": cfg["target_package"],
        "target_packages": cfg["target_packages"],
        "allowed_packages": cfg["allowed_packages"],
        "kind": cfg["kind"],
        "status": "NOT_RUN",
        "ok": False,
        "reason": None,
        "mutated": False,
        "memory_state": "unmodified",
        "disk_state": "unchanged_by_run",
        "mutation_state": "not_started",
        "readback_completed": False,
        "accepted": None,
        "saved": False,
        "rolled_back": False,
        "rollback_verified": False,
        "rollback_outcome": None,
        "save_outcome": None,
        "reconciliation_required": False,
        "scope_enforced": scope_enforced,
        "scope_guard": {
            "enforced": scope_enforced,
            "mode": ("guarded_exact_package_targets" if scope_enforced
                     else "advisory_unguarded_callbacks"),
            "adapter": "GuardedMicroAdapter" if scope_enforced else None,
            "allowed_packages": list(cfg["allowed_packages"]),
            "target_packages": list(cfg["target_packages"]),
            "unguarded_callbacks": unguarded_callbacks,
            "sandbox": False,
        },
        "deadline_exceeded": False,
        "hard_deadline": False,
        "enforcement": ENFORCEMENT,
    }

    def finish(status, reason=None, **extra):
        result.update(status=status, ok=(status == "PASS"), reason=reason, **extra)
        snapshot = watchdog.snapshot()
        result["deadline_exceeded"] = snapshot["deadline_exceeded"]
        result["watchdog"] = snapshot
        telemetry.finish()
        result["telemetry"] = telemetry.to_dict()
        return result

    def safe_rollback(reason):
        result["disk_state"] = "unchanged_by_run"
        try:
            with watchdog.batch("rollback", safety=True):
                rollback_result = rollback(copy.deepcopy(baseline))
        except Exception as exc:
            result["rollback_error"] = type(exc).__name__
            result["rollback_outcome"] = "exception"
            result["rollback_verified"] = False
            result["memory_state"] = "unknown"
            result["reconciliation_required"] = True
            return finish("RECONCILIATION_REQUIRED", reason)
        if rollback_result is not True:
            result["rollback_outcome"] = (
                "false" if rollback_result is False else "noop_or_ambiguous")
            result["rollback_verified"] = False
            result["memory_state"] = "unknown"
            result["reconciliation_required"] = True
            return finish("RECONCILIATION_REQUIRED", reason)
        try:
            with watchdog.batch("rollback_readback", safety=True):
                rollback_observed = rollback_readback()
        except Exception as exc:
            result["rollback_error"] = type(exc).__name__
            result["rollback_outcome"] = "readback_error"
            result["rollback_verified"] = False
            result["memory_state"] = "unknown"
            result["reconciliation_required"] = True
            return finish("RECONCILIATION_REQUIRED", reason)
        try:
            if rollback_verifier is not None:
                verified = bool(rollback_verifier(
                    copy.deepcopy(baseline), rollback_observed))
            else:
                if not _snapshot_safe(baseline):
                    raise TypeError("explicit rollback_verifier required for non-snapshot baseline")
                verified = (rollback_observed == baseline)
        except Exception as exc:
            result["rollback_error"] = type(exc).__name__
            result["rollback_outcome"] = "verifier_error"
            result["rollback_verified"] = False
            result["memory_state"] = "unknown"
            result["reconciliation_required"] = True
            return finish("RECONCILIATION_REQUIRED", reason)
        if not verified:
            result["rollback_outcome"] = "mismatch"
            result["rollback_verified"] = False
            result["memory_state"] = "unknown"
            result["reconciliation_required"] = True
            return finish("RECONCILIATION_REQUIRED", reason)
        telemetry.add("rollbacks")
        result["rolled_back"] = True
        result["rollback_verified"] = True
        result["rollback_outcome"] = "verified"
        result["memory_state"] = "baseline"
        result["disk_state"] = "unchanged_by_run"
        return finish("ROLLED_BACK", reason)

    try:
        with watchdog.batch("baseline"):
            baseline = copy.deepcopy(capture_baseline())
    except CooperativeStop:
        return finish("STOPPED_BEFORE_MUTATION", "deadline_before_baseline")
    except Exception as exc:
        return finish("BASELINE_FAILED", "baseline_error", error=type(exc).__name__)

    if rollback_verifier is None and not _snapshot_safe(baseline):
        return finish("BASELINE_FAILED", "baseline_snapshot_contract_required")

    if preconditions is not None:
        try:
            with watchdog.batch("preconditions"):
                satisfied = bool(preconditions(copy.deepcopy(baseline)))
        except CooperativeStop:
            return finish("STOPPED_BEFORE_MUTATION", "deadline_before_mutation")
        except Exception as exc:
            return finish("PRECONDITION_FAILED", "preconditions_error",
                          error=type(exc).__name__)
        if not satisfied:
            return finish("PRECONDITION_FAILED", "preconditions_unsatisfied")

    try:
        with watchdog.batch("mutation"):
            telemetry.add("mutations")
            if cfg["kind"] == "script":
                telemetry.add("scripts")
            result["mutated"] = True
            result["mutation_state"] = "in_flight"
            if mutation_entries is not None:
                mutation_result = adapter.mutate(mutation_entries)
            else:
                mutation_result = mutate_batch()
            result["mutation_state"] = "completed"
    except CooperativeStop:
        result["mutated"] = False
        result["mutation_state"] = "not_started"
        return finish("STOPPED_BEFORE_MUTATION", "deadline_before_mutation")
    except Exception as exc:
        result["error"] = type(exc).__name__
        if _is_definite_mutation_failure(exc):
            result["mutated"] = False
            result["mutation_state"] = "definite_failure"
            return safe_rollback("mutation_error")
        result["mutation_state"] = "unknown"
        result["memory_state"] = "unknown"
        result["disk_state"] = "unknown"
        result["reconciliation_required"] = True
        return finish("RECONCILIATION_REQUIRED", "mutation_unknown")

    try:
        with watchdog.batch("readback", safety=True):
            observed = readback()
    except Exception as exc:
        result["readback_error"] = type(exc).__name__
        return safe_rollback("readback_error")
    result["readback_completed"] = True

    try:
        accepted = bool(accept(copy.deepcopy(baseline), observed, mutation_result))
    except Exception as exc:
        accepted = False
        result["accept_error"] = type(exc).__name__
    result["accepted"] = accepted
    if not accepted:
        return safe_rollback("acceptance_failed")
    result["memory_state"] = "accepted"
    result["disk_state"] = "unchanged_by_run"

    try:
        with watchdog.batch("save", safety=True):
            if save_entries is not None:
                save_results = adapter.save(save_entries)
                if all(value is True for value in save_results.values()):
                    save_outcome = "verified"
                elif any(value is False for value in save_results.values()):
                    save_outcome = "false"
                else:
                    save_outcome = "ambiguous"
            else:
                save_result = save_targeted()
                if save_result is True:
                    save_outcome = "verified"
                elif save_result is False:
                    save_outcome = "false"
                else:
                    save_outcome = "ambiguous"
    except Exception as exc:
        result["save_error"] = type(exc).__name__
        result["save_outcome"] = "exception"
        result["memory_state"] = "accepted"
        result["disk_state"] = "unknown"
        result["reconciliation_required"] = True
        return finish("RECONCILIATION_REQUIRED", "save_error")
    if save_outcome != "verified":
        result["save_outcome"] = save_outcome
        result["memory_state"] = "accepted"
        result["disk_state"] = "unknown"
        result["reconciliation_required"] = True
        return finish("RECONCILIATION_REQUIRED", "save_unverified")
    result["save_outcome"] = "verified"
    result["saved"] = True
    result["memory_state"] = "accepted"
    result["disk_state"] = "verified_saved"
    return finish("PASS", None)
