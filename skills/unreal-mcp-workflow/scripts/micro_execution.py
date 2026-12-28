"""Host-side MICRO watchdog, telemetry and single-batch edit wrapper.

No Unreal import or network dependency. Enforcement is cooperative at atomic
batch boundaries only: an in-flight callback is never interrupted, and the
deadline is never claimed to be a hard process/editor kill. Callbacks receive
no engine access from this module; callers record observed MCP/token/cost
counters explicitly. Unknown counters stay None and are listed as unavailable.
"""
from contextlib import contextmanager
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
    kind = plan.get("kind", "script")
    if kind not in ("script", "native_batch"):
        raise ValueError("kind must be script or native_batch")
    budget = resolve_mode(plan.get("mode", "MICRO"), plan.get("budget_s"))
    return {"target_package": target, "allowed_packages": list(allowed), "kind": kind, **budget}


def run_micro_edit(plan, *, capture_baseline, mutate_batch, readback, accept,
                   save_targeted, rollback, preconditions=None,
                   telemetry=None, clock=time.monotonic):
    """Run one exact identified MICRO edit with one mutation batch and safety.

    Order: baseline (before any mutation/regeneration), optional preconditions,
    one mutation batch, readback/reconciliation, acceptance, then targeted save
    only if accepted or safe rollback on failure. After the cooperative deadline
    no new MICRO work is admitted; readback/rollback/verified save may finish as
    safety completion and are reported transparently.
    """
    cfg = validate_plan(plan)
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
        "allowed_packages": cfg["allowed_packages"],
        "kind": cfg["kind"],
        "status": "NOT_RUN",
        "ok": False,
        "reason": None,
        "mutated": False,
        "readback_completed": False,
        "accepted": None,
        "saved": False,
        "rolled_back": False,
        "reconciliation_required": False,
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
        result["mutated"] = True
        try:
            with watchdog.batch("rollback", safety=True):
                rollback(baseline)
        except Exception as exc:
            result["reconciliation_required"] = True
            return finish("RECONCILIATION_REQUIRED", reason,
                          rollback_error=type(exc).__name__)
        telemetry.add("rollbacks")
        result["rolled_back"] = True
        return finish("ROLLED_BACK", reason)

    try:
        with watchdog.batch("baseline"):
            baseline = capture_baseline()
    except CooperativeStop:
        return finish("STOPPED_BEFORE_MUTATION", "deadline_before_baseline")
    except Exception as exc:
        return finish("BASELINE_FAILED", "baseline_error", error=type(exc).__name__)

    if preconditions is not None:
        try:
            with watchdog.batch("preconditions"):
                satisfied = bool(preconditions(baseline))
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
            mutation_result = mutate_batch()
    except CooperativeStop:
        result["mutated"] = False
        return finish("STOPPED_BEFORE_MUTATION", "deadline_before_mutation")
    except Exception as exc:
        result["error"] = type(exc).__name__
        return safe_rollback("mutation_error")

    try:
        with watchdog.batch("readback", safety=True):
            observed = readback()
    except Exception:
        return safe_rollback("readback_error")
    result["readback_completed"] = True

    try:
        accepted = bool(accept(baseline, observed, mutation_result))
    except Exception:
        accepted = False
    result["accepted"] = accepted
    if not accepted:
        return safe_rollback("acceptance_failed")

    try:
        with watchdog.batch("save", safety=True):
            save_targeted()
    except Exception:
        return safe_rollback("save_error")
    result["saved"] = True
    return finish("PASS", None)
