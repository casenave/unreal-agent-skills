"""Deterministic offline tests for MICRO watchdog, telemetry and safe edit flow."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/unreal-mcp-workflow/scripts"))
from batch_executor import execute_batch
from execution_metrics import ExecutionMetrics
from micro_execution import (
    ENFORCEMENT, AmbiguousMutationError, CooperativeStop, CooperativeWatchdog,
    DefiniteMutationError, GuardedMicroAdapter, MicroTelemetry, ScopeViolation,
    resolve_mode, run_micro_edit,
)


class FakeClock:
    def __init__(self, t=0.0):
        self.t = float(t)

    def __call__(self):
        return self.t

    def advance(self, seconds):
        self.t += seconds


def _plan(mode="MICRO", budget_s=None, kind="script"):
    plan = {
        "mode": mode,
        "target_package": "/Game/Micro/PCG_Test",
        "allowed_packages": ["/Game/Micro"],
        "kind": kind,
    }
    if budget_s is not None:
        plan["budget_s"] = budget_s
    return plan


class WatchdogTests(unittest.TestCase):
    def test_deadline_finishes_in_flight_then_blocks_new_batches(self):
        clock = FakeClock()
        watchdog = CooperativeWatchdog(10.0, mode="MICRO", clock=clock)
        admitted = []
        watchdog.admit("mutation")
        admitted.append("mutation")
        clock.advance(12.0)
        self.assertTrue(watchdog.complete("mutation"))
        self.assertEqual(admitted, ["mutation"])
        with self.assertRaises(CooperativeStop) as ctx:
            watchdog.admit("next")
        self.assertEqual(ctx.exception.reason, "deadline")
        snapshot = watchdog.snapshot()
        self.assertFalse(snapshot["hard_deadline"])
        self.assertFalse(snapshot["interrupted_in_flight"])
        self.assertTrue(snapshot["deadline_exceeded"])
        self.assertTrue(snapshot["stopped"])
        self.assertAlmostEqual(snapshot["overrun_s"], 2.0)
        self.assertEqual(snapshot["enforcement"], ENFORCEMENT)
        watchdog.admit("reconcile", safety=True)
        watchdog.complete("reconcile")
        self.assertEqual(watchdog.snapshot()["safety_batches_after_deadline"], 1)

    def test_batch_executor_stops_admission_at_atomic_boundary(self):
        clock = FakeClock()
        watchdog = CooperativeWatchdog(10.0, clock=clock)
        invoked = []

        def invoke(op, done):
            invoked.append(op["name"])
            clock.advance(11.0)
            return {"ok": True}

        operations = {
            "a": {"name": "a"},
            "b": {"name": "b", "depends": ["a"]},
        }
        result = {}
        metrics = ExecutionMetrics()
        with self.assertRaises(CooperativeStop):
            execute_batch(operations, invoke, lambda op, value: True, metrics,
                          result=result, watchdog=watchdog)
        self.assertEqual(invoked, ["a"])
        counts = json.loads(result["audit_marker"].split(" ", 1)[1])["counts"]
        self.assertEqual(counts["native_calls"], 1)
        self.assertTrue(watchdog.snapshot()["deadline_exceeded"])


class MicroFlowTests(unittest.TestCase):
    def _success_run(self, mode="MICRO", budget_s=None, overrun=0.0):
        clock = FakeClock()
        telemetry = MicroTelemetry(clock=clock)
        state = {"z": 100.0, "saved": False}
        events = []

        def capture_baseline():
            events.append("baseline")
            return {"z": state["z"]}

        def mutate_batch():
            events.append("mutate")
            assert events.index("baseline") < events.index("mutate")
            telemetry.record_mcp(attempts=1, successes=1, failures=0)
            telemetry.record_regeneration(explicit=0)  # implicit regeneration unobservable
            state["z"] += 1.0  # exact +1cm PCG point Z
            clock.advance(2.0 + overrun)
            return {"applied": True}

        def readback():
            events.append("readback")
            clock.advance(1.0)
            return {"z": state["z"]}

        def accept(baseline, observed, mutation_result):
            events.append("accept")
            return observed["z"] == baseline["z"] + 1.0

        def save_targeted():
            events.append("save")
            assert events.index("accept") < events.index("save")
            state["saved"] = True
            clock.advance(0.5)
            return True

        def rollback(baseline):
            events.append("rollback")
            state["z"] = baseline["z"]
            return True

        result = run_micro_edit(
            _plan(mode, budget_s), capture_baseline=capture_baseline,
            mutate_batch=mutate_batch, readback=readback, accept=accept,
            save_targeted=save_targeted, rollback=rollback,
            telemetry=telemetry, clock=clock,
        )
        return result, state, events, telemetry

    def test_false_negative_regression_known_good_edit_passes_with_premutation_baseline(self):
        result, state, events, _ = self._success_run()
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["ok"])
        self.assertTrue(result["saved"])
        self.assertFalse(result["rolled_back"])
        self.assertFalse(result["reconciliation_required"])
        self.assertTrue(state["saved"])
        self.assertFalse(result["scope_enforced"])
        self.assertEqual(result["scope_guard"]["mode"], "advisory_unguarded_callbacks")
        self.assertEqual(result["scope_guard"]["unguarded_callbacks"],
                         ["mutate_batch", "save_targeted"])
        self.assertEqual(result["memory_state"], "accepted")
        self.assertEqual(result["disk_state"], "verified_saved")
        self.assertEqual(events, ["baseline", "mutate", "readback", "accept", "save"])
        telemetry = result["telemetry"]
        self.assertEqual(telemetry["elapsed_s"], 3.5)
        self.assertEqual(telemetry["mutations"], 1)
        self.assertEqual(telemetry["scripts"], 1)
        self.assertEqual(telemetry["rollbacks"], 0)
        self.assertEqual(telemetry["mcp_attempts"], 1)
        self.assertEqual(telemetry["mcp_successes"], 1)
        self.assertEqual(telemetry["mcp_failures"], 0)
        self.assertEqual(telemetry["explicit_regenerations"], 0)
        self.assertIsNone(telemetry["implicit_regenerations"])
        self.assertIn("implicit_regenerations", telemetry["unavailable"])
        self.assertIsNone(telemetry["cost_usd"])
        self.assertIn("cost_usd", telemetry["unavailable"])
        json.dumps(result, sort_keys=True)

    def test_known_good_edit_overrun_finishes_safety_and_reports_deadline(self):
        result, state, events, _ = self._success_run(overrun=90.0)
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["saved"])
        self.assertTrue(result["deadline_exceeded"])
        self.assertFalse(result["hard_deadline"])
        self.assertFalse(result["watchdog"]["interrupted_in_flight"])
        self.assertEqual(result["watchdog"]["safety_batches_after_deadline"], 2)
        self.assertGreater(result["watchdog"]["overrun_s"], 0)
        self.assertEqual(events, ["baseline", "mutate", "readback", "accept", "save"])
        self.assertTrue(state["saved"])

    def test_deadline_during_baseline_stops_before_any_mutation(self):
        clock = FakeClock()
        calls = []

        def baseline():
            calls.append("baseline")
            clock.advance(70.0)
            return {"z": 100.0}

        def mutate():
            calls.append("mutate")
            return {}

        result = run_micro_edit(
            _plan("MICRO"), capture_baseline=baseline, mutate_batch=mutate,
            readback=lambda: calls.append("readback"),
            accept=lambda *args: True,
            save_targeted=lambda: calls.append("save"),
            rollback=lambda baseline: calls.append("rollback"),
            clock=clock,
        )
        self.assertEqual(result["status"], "STOPPED_BEFORE_MUTATION")
        self.assertEqual(result["reason"], "deadline_before_mutation")
        self.assertFalse(result["ok"])
        self.assertFalse(result["mutated"])
        self.assertEqual(calls, ["baseline"])
        self.assertTrue(result["deadline_exceeded"])
        self.assertEqual(result["telemetry"]["mutations"], 0)
        self.assertEqual(result["telemetry"]["scripts"], 0)
        self.assertEqual(result["telemetry"]["rollbacks"], 0)
        self.assertIsNone(result["telemetry"]["mcp_attempts"])

    def test_preconditions_failure_stops_before_mutation(self):
        calls = []
        result = run_micro_edit(
            _plan("MICRO"), capture_baseline=lambda: (calls.append("baseline"), 100)[1],
            preconditions=lambda baseline: False,
            mutate_batch=lambda: calls.append("mutate"),
            readback=lambda: calls.append("readback"),
            accept=lambda *args: True,
            save_targeted=lambda: calls.append("save"),
            rollback=lambda baseline: calls.append("rollback"),
            clock=FakeClock(),
        )
        self.assertEqual(result["status"], "PRECONDITION_FAILED")
        self.assertFalse(result["mutated"])
        self.assertEqual(calls, ["baseline"])

    def test_rejection_rolls_back_without_save_and_rollback_failure_reconciles(self):
        calls = []
        result = run_micro_edit(
            _plan("MICRO"), capture_baseline=lambda: {"z": 100.0},
            mutate_batch=lambda: {"z": 102.0}, readback=lambda: {"z": 102.0},
            rollback_readback=lambda: {"z": 100.0},
            accept=lambda baseline, observed, mutation: False,
            save_targeted=lambda: calls.append("save"),
            rollback=lambda baseline: (calls.append("rollback"), True)[1],
            clock=FakeClock(),
        )
        self.assertEqual(result["status"], "ROLLED_BACK")
        self.assertEqual(result["reason"], "acceptance_failed")
        self.assertFalse(result["saved"])
        self.assertTrue(result["rolled_back"])
        self.assertTrue(result["rollback_verified"])
        self.assertEqual(result["rollback_outcome"], "verified")
        self.assertEqual(result["memory_state"], "baseline")
        self.assertEqual(result["disk_state"], "unchanged_by_run")
        self.assertEqual(calls, ["rollback"])
        self.assertEqual(result["telemetry"]["rollbacks"], 1)

        def broken_rollback(baseline):
            raise RuntimeError("rollback failed")

        result = run_micro_edit(
            _plan("MICRO"), capture_baseline=lambda: {"z": 100.0},
            mutate_batch=lambda: {"z": 102.0}, readback=lambda: {"z": 102.0},
            accept=lambda *args: False, save_targeted=lambda: None,
            rollback=broken_rollback, clock=FakeClock(),
        )
        self.assertEqual(result["status"], "RECONCILIATION_REQUIRED")
        self.assertTrue(result["reconciliation_required"])
        self.assertFalse(result["rolled_back"])
        self.assertFalse(result["rollback_verified"])
        self.assertEqual(result["rollback_outcome"], "exception")
        self.assertEqual(result["rollback_error"], "RuntimeError")
        self.assertEqual(result["memory_state"], "unknown")
        self.assertFalse(result["saved"])

    def test_rejection_after_deadline_still_rolls_back_and_reports(self):
        clock = FakeClock()

        def mutate():
            clock.advance(70.0)
            return {"z": 102.0}

        calls = []
        result = run_micro_edit(
            _plan("MICRO"), capture_baseline=lambda: {"z": 100.0},
            mutate_batch=mutate, readback=lambda: {"z": 102.0},
            rollback_readback=lambda: {"z": 100.0},
            accept=lambda *args: False,
            save_targeted=lambda: calls.append("save"),
            rollback=lambda baseline: (calls.append("rollback"), True)[1], clock=clock,
        )
        self.assertEqual(result["status"], "ROLLED_BACK")
        self.assertTrue(result["deadline_exceeded"])
        self.assertEqual(result["watchdog"]["safety_batches_after_deadline"], 3)
        self.assertEqual(calls, ["rollback"])
        self.assertFalse(result["saved"])

    def test_definite_mutation_error_rolls_back_using_saved_baseline(self):
        calls = []

        def mutate():
            raise DefiniteMutationError("validation failed before write")

        result = run_micro_edit(
            _plan("MICRO"), capture_baseline=lambda: {"z": 100.0},
            mutate_batch=mutate, readback=lambda: calls.append("readback"),
            rollback_readback=lambda: {"z": 100.0},
            accept=lambda *args: True, save_targeted=lambda: calls.append("save"),
            rollback=lambda baseline: (calls.append(("rollback", baseline["z"])), True)[1],
            clock=FakeClock(),
        )
        self.assertEqual(result["status"], "ROLLED_BACK")
        self.assertEqual(result["reason"], "mutation_error")
        self.assertEqual(result["error"], "DefiniteMutationError")
        self.assertEqual(result["mutation_state"], "definite_failure")
        self.assertFalse(result["mutated"])
        self.assertTrue(result["rollback_verified"])
        self.assertTrue(result["rolled_back"])
        self.assertEqual(calls, [("rollback", 100.0)])
        self.assertFalse(result["saved"])

    def test_ambiguous_or_unmarked_mutation_error_reconciles_without_rollback(self):
        for exc in (AmbiguousMutationError("transport timeout"),
                    OSError("transport failed"), RuntimeError("unknown outcome")):
            with self.subTest(error=type(exc).__name__):
                calls = []

                def mutate(error=exc):
                    raise error

                result = run_micro_edit(
                    _plan("MICRO"), capture_baseline=lambda: {"z": 100.0},
                    mutate_batch=mutate, readback=lambda: calls.append("readback"),
                    accept=lambda *args: True, save_targeted=lambda: calls.append("save"),
                    rollback=lambda baseline: calls.append("rollback"),
                    clock=FakeClock(),
                )
                self.assertEqual(result["status"], "RECONCILIATION_REQUIRED")
                self.assertEqual(result["reason"], "mutation_unknown")
                self.assertTrue(result["reconciliation_required"])
                self.assertFalse(result["saved"])
                self.assertFalse(result["rolled_back"])
                self.assertFalse(result["rollback_verified"])
                self.assertEqual(result["mutation_state"], "unknown")
                self.assertEqual(result["memory_state"], "unknown")
                self.assertEqual(result["disk_state"], "unknown")
                self.assertEqual(calls, [])
                self.assertEqual(result["telemetry"]["rollbacks"], 0)

    def test_rollback_noop_true_return_reconciles_and_never_claims_restored(self):
        state = {"z": 100.0}
        calls = []

        def mutate():
            state["z"] = 102.0
            return {"applied": True}

        def rollback(baseline):
            calls.append("rollback")
            return True  # no-op despite True return

        result = run_micro_edit(
            _plan("MICRO"), capture_baseline=lambda: {"z": state["z"]},
            mutate_batch=mutate, readback=lambda: {"z": state["z"]},
            accept=lambda *args: False,
            save_targeted=lambda: calls.append("save"),
            rollback=rollback, clock=FakeClock(),
        )
        self.assertEqual(result["status"], "RECONCILIATION_REQUIRED")
        self.assertEqual(result["reason"], "acceptance_failed")
        self.assertFalse(result["saved"])
        self.assertFalse(result["rolled_back"])
        self.assertFalse(result["rollback_verified"])
        self.assertTrue(result["reconciliation_required"])
        self.assertEqual(result["rollback_outcome"], "mismatch")
        self.assertEqual(result["memory_state"], "unknown")
        self.assertEqual(result["disk_state"], "unchanged_by_run")
        self.assertEqual(result["telemetry"]["rollbacks"], 0)
        self.assertEqual(calls, ["rollback"])
        self.assertEqual(state["z"], 102.0)

    def test_rollback_false_or_none_return_reconciles_before_readback(self):
        for return_value in (False, None):
            with self.subTest(return_value=return_value):
                calls = []
                readbacks = []
                result = run_micro_edit(
                    _plan("MICRO"), capture_baseline=lambda: {"z": 100.0},
                    mutate_batch=lambda: {"z": 102.0}, readback=lambda: {"z": 102.0},
                    accept=lambda *args: False,
                    save_targeted=lambda: calls.append("save"),
                    rollback=lambda baseline, ret=return_value: (calls.append("rollback"), ret)[1],
                    rollback_readback=lambda: readbacks.append("readback"),
                    clock=FakeClock(),
                )
                self.assertEqual(result["status"], "RECONCILIATION_REQUIRED")
                self.assertTrue(result["reconciliation_required"])
                self.assertFalse(result["rolled_back"])
                self.assertFalse(result["rollback_verified"])
                self.assertEqual(result["rollback_outcome"],
                                 "false" if return_value is False else "noop_or_ambiguous")
                self.assertEqual(calls, ["rollback"])
                self.assertEqual(readbacks, [])
                self.assertEqual(result["telemetry"]["rollbacks"], 0)

    def test_rollback_mismatched_readback_reconciles(self):
        cases = [
            ("snapshot_mismatch", None, {"z": 99.0}),
            ("explicit_false", lambda baseline, observed: False, {"z": 100.0}),
        ]
        for label, verifier, readback_value in cases:
            with self.subTest(case=label):
                result = run_micro_edit(
                    _plan("MICRO"), capture_baseline=lambda: {"z": 100.0},
                    mutate_batch=lambda: {"z": 102.0}, readback=lambda: {"z": 102.0},
                    rollback_readback=lambda value=readback_value: value,
                    rollback_verifier=verifier,
                    accept=lambda *args: False, save_targeted=lambda: None,
                    rollback=lambda baseline: True, clock=FakeClock(),
                )
                self.assertEqual(result["status"], "RECONCILIATION_REQUIRED")
                self.assertTrue(result["reconciliation_required"])
                self.assertFalse(result["rolled_back"])
                self.assertFalse(result["rollback_verified"])
                self.assertEqual(result["rollback_outcome"], "mismatch")
                self.assertEqual(result["memory_state"], "unknown")
                self.assertEqual(result["telemetry"]["rollbacks"], 0)

    def test_explicit_rollback_verifier_verifies_baseline_equivalence(self):
        verified = []
        result = run_micro_edit(
            _plan("MICRO"), capture_baseline=lambda: {"z": 100.0},
            mutate_batch=lambda: {"z": 102.0}, readback=lambda: {"z": 102.0},
            rollback_readback=lambda: {"z": 100.0},
            rollback_verifier=lambda baseline, observed: (
                verified.append((baseline, observed)), baseline == observed)[1],
            accept=lambda *args: False, save_targeted=lambda: None,
            rollback=lambda baseline: True, clock=FakeClock(),
        )
        self.assertEqual(result["status"], "ROLLED_BACK")
        self.assertTrue(result["rolled_back"])
        self.assertTrue(result["rollback_verified"])
        self.assertEqual(result["rollback_outcome"], "verified")
        self.assertEqual(verified, [({"z": 100.0}, {"z": 100.0})])

    def test_rollback_readback_error_reconciles_without_claiming_restored(self):
        def broken_readback():
            raise RuntimeError("readback transport failed")

        result = run_micro_edit(
            _plan("MICRO"), capture_baseline=lambda: {"z": 100.0},
            mutate_batch=lambda: {"z": 102.0}, readback=lambda: {"z": 102.0},
            rollback_readback=broken_readback,
            accept=lambda *args: False, save_targeted=lambda: None,
            rollback=lambda baseline: True, clock=FakeClock(),
        )
        self.assertEqual(result["status"], "RECONCILIATION_REQUIRED")
        self.assertTrue(result["reconciliation_required"])
        self.assertFalse(result["rolled_back"])
        self.assertFalse(result["rollback_verified"])
        self.assertEqual(result["rollback_outcome"], "readback_error")
        self.assertEqual(result["rollback_error"], "RuntimeError")
        self.assertEqual(result["memory_state"], "unknown")
        self.assertEqual(result["disk_state"], "unchanged_by_run")
        self.assertEqual(result["telemetry"]["rollbacks"], 0)

    def test_baseline_is_deep_copied_and_non_snapshot_requires_verifier(self):
        state = {"z": 100.0}
        seen_baseline = []

        def mutate():
            state["z"] = 101.0
            return {"applied": True}

        result = run_micro_edit(
            _plan("MICRO"), capture_baseline=lambda: state,
            mutate_batch=mutate, readback=lambda: {"z": state["z"]},
            accept=lambda baseline, observed, mutation: (
                seen_baseline.append(baseline["z"])
                or (baseline["z"] == 100.0 and observed["z"] == 101.0)),
            save_targeted=lambda: True, rollback=lambda baseline: True,
            clock=FakeClock(),
        )
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(seen_baseline, [100.0])
        self.assertEqual(state["z"], 101.0)

        class Box:
            def __init__(self, value):
                self.value = value

        calls = []
        rejected = run_micro_edit(
            _plan("MICRO"), capture_baseline=lambda: Box(1),
            mutate_batch=lambda: calls.append("mutate"),
            readback=lambda: calls.append("readback"),
            accept=lambda *args: True,
            save_targeted=lambda: calls.append("save"),
            rollback=lambda baseline: calls.append("rollback") or True,
            clock=FakeClock(),
        )
        self.assertEqual(rejected["status"], "BASELINE_FAILED")
        self.assertEqual(rejected["reason"], "baseline_snapshot_contract_required")
        self.assertEqual(calls, [])

        calls = []
        accepted = run_micro_edit(
            _plan("MICRO"), capture_baseline=lambda: Box(1),
            mutate_batch=lambda: calls.append("mutate") or Box(2),
            readback=lambda: {"value": 2},
            accept=lambda baseline, observed, mutation: observed["value"] == 2,
            save_targeted=lambda: True,
            rollback=lambda baseline: True,
            rollback_verifier=lambda baseline, observed: (
                isinstance(baseline, Box) and observed.get("value") == baseline.value),
            clock=FakeClock(),
        )
        self.assertEqual(accepted["status"], "PASS")
        self.assertEqual(accepted["rollback_outcome"], None)

    def test_unverified_or_partial_save_reconciles_without_rollback_or_retry(self):
        cases = (
            ("false_save", "false", None),
            ("none_save", "ambiguous", None),
            ("truthy_non_true_save", "ambiguous", None),
            ("exception_partial_persistence", "exception", "OSError"),
        )
        for label, expected_outcome, expected_error in cases:
            with self.subTest(case=label):
                state = {"z": 100.0, "partially_persisted": False}
                calls = []

                def save(label=label, state=state, calls=calls):
                    calls.append("save")
                    if label == "exception_partial_persistence":
                        state["partially_persisted"] = True
                        raise OSError("connection lost after partial write")
                    if label == "false_save":
                        return False
                    if label == "none_save":
                        return None
                    return 1

                result = run_micro_edit(
                    _plan("MICRO"), capture_baseline=lambda: {"z": 100.0},
                    mutate_batch=lambda: (state.__setitem__("z", 101.0) or {"applied": True}),
                    readback=lambda: {"z": state["z"]},
                    accept=lambda baseline, observed, mutation: observed["z"] == 101.0,
                    save_targeted=save,
                    rollback=lambda baseline: calls.append("rollback"),
                    clock=FakeClock(),
                )
                self.assertEqual(result["status"], "RECONCILIATION_REQUIRED")
                self.assertIn(result["reason"], ("save_unverified", "save_error"))
                self.assertTrue(result["reconciliation_required"])
                self.assertFalse(result["saved"])
                self.assertFalse(result["rolled_back"])
                self.assertFalse(result["rollback_verified"])
                self.assertEqual(result["save_outcome"], expected_outcome)
                self.assertEqual(result["memory_state"], "accepted")
                self.assertEqual(result["disk_state"], "unknown")
                self.assertEqual(result["telemetry"]["rollbacks"], 0)
                self.assertEqual(calls, ["save"])
                self.assertEqual(state["z"], 101.0)
                if expected_error is not None:
                    self.assertEqual(result["save_error"], expected_error)
                    self.assertTrue(state["partially_persisted"])

    def test_partial_multi_package_save_reconciles_without_rollback(self):
        plan = {**_plan(), "target_packages": [
            "/Game/Micro/PCG_Test", "/Game/Micro/Maps/L_Test"]}
        disk = {"saved": []}
        save_calls = []
        rollback_calls = []

        def save_pcg():
            save_calls.append("pcg")
            disk["saved"].append("pcg")
            return True

        def save_map():
            save_calls.append("map")
            disk["saved"].append("map_partial")
            return False

        result = run_micro_edit(
            plan, capture_baseline=lambda: {"z": 100.0},
            mutate_batch={"/Game/Micro/PCG_Test": lambda: {"applied": True}},
            readback=lambda: {"z": 101.0},
            accept=lambda baseline, observed, mutation: True,
            save_targeted={
                "/Game/Micro/PCG_Test": save_pcg,
                "/Game/Micro/Maps/L_Test": save_map,
            },
            rollback=lambda baseline: rollback_calls.append("rollback") or True,
            clock=FakeClock(),
        )
        self.assertEqual(result["status"], "RECONCILIATION_REQUIRED")
        self.assertEqual(result["reason"], "save_unverified")
        self.assertEqual(result["save_outcome"], "false")
        self.assertTrue(result["reconciliation_required"])
        self.assertFalse(result["saved"])
        self.assertFalse(result["rolled_back"])
        self.assertEqual(result["memory_state"], "accepted")
        self.assertEqual(result["disk_state"], "unknown")
        self.assertEqual(save_calls, ["pcg", "map"])
        self.assertEqual(disk["saved"], ["pcg", "map_partial"])
        self.assertEqual(rollback_calls, [])
        self.assertEqual(result["telemetry"]["rollbacks"], 0)

    def test_guarded_valid_multi_package_target_including_map_passes(self):
        plan = {**_plan(), "target_packages": [
            "/Game/Micro/PCG_Test", "/Game/Micro/Maps/L_Test"]}
        state = {"z": 100.0, "saved": []}
        calls = []

        def mutate_pcg():
            calls.append("mutate_pcg")
            state["z"] = 101.0
            return {"applied": True}

        def mutate_map():
            calls.append("mutate_map")
            return {"placed": True}

        def save_for(target):
            def save():
                calls.append(("save", target))
                state["saved"].append(target)
                return True
            return save

        result = run_micro_edit(
            plan, capture_baseline=lambda: {"z": state["z"]},
            mutate_batch={
                "/Game/Micro/PCG_Test": mutate_pcg,
                "/Game/Micro/Maps/L_Test": mutate_map,
            },
            readback=lambda: {"z": state["z"]},
            accept=lambda baseline, observed, mutation: observed["z"] == 101.0,
            save_targeted={
                "/Game/Micro/PCG_Test": save_for("/Game/Micro/PCG_Test"),
                "/Game/Micro/Maps/L_Test": save_for("/Game/Micro/Maps/L_Test"),
            },
            rollback=lambda baseline: True, clock=FakeClock(),
        )
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["ok"])
        self.assertTrue(result["saved"])
        self.assertFalse(result["rolled_back"])
        self.assertFalse(result["reconciliation_required"])
        self.assertTrue(result["scope_enforced"])
        self.assertEqual(result["scope_guard"]["mode"], "guarded_exact_package_targets")
        self.assertEqual(result["scope_guard"]["adapter"], "GuardedMicroAdapter")
        self.assertEqual(result["target_packages"],
                         ["/Game/Micro/PCG_Test", "/Game/Micro/Maps/L_Test"])
        self.assertEqual(result["memory_state"], "accepted")
        self.assertEqual(result["disk_state"], "verified_saved")
        self.assertEqual(calls, [
            "mutate_pcg", "mutate_map",
            ("save", "/Game/Micro/PCG_Test"),
            ("save", "/Game/Micro/Maps/L_Test"),
        ])
        self.assertEqual(state["saved"],
                         ["/Game/Micro/PCG_Test", "/Game/Micro/Maps/L_Test"])

    def test_guarded_dispatch_rejects_out_of_scope_before_invoking(self):
        calls = []
        plan = {**_plan(), "target_packages": ["/Game/Micro/PCG_Test"]}
        with self.assertRaises(ScopeViolation):
            run_micro_edit(
                plan, capture_baseline=lambda: calls.append("baseline") or {"z": 100.0},
                mutate_batch={
                    "/Game/Micro/PCG_Test": lambda: calls.append("mutate_ok"),
                    "/Game/Micro2/PCG_Test": lambda: calls.append("mutate_bad"),
                },
                readback=lambda: {"z": 101.0}, accept=lambda *args: True,
                save_targeted={"/Game/Micro/PCG_Test": lambda: True},
                rollback=lambda baseline: True, clock=FakeClock(),
            )
        self.assertEqual(calls, [])
        with self.assertRaises(ScopeViolation):
            run_micro_edit(
                plan, capture_baseline=lambda: calls.append("baseline") or {"z": 100.0},
                mutate_batch={"/Game/Micro/PCG_Test": lambda: calls.append("mutate")},
                readback=lambda: {"z": 101.0}, accept=lambda *args: True,
                save_targeted={
                    "/Game/Micro/PCG_Test": lambda: True,
                    "/Game/Other/X": lambda: calls.append("save_bad"),
                },
                rollback=lambda baseline: True, clock=FakeClock(),
            )
        self.assertEqual(calls, [])

        adapter = GuardedMicroAdapter(["/Game/Micro"], ["/Game/Micro/PCG_Test"])
        invoked = []
        with self.assertRaises(ScopeViolation):
            adapter.mutate({"/Game/Micro/Maps/L_Test": lambda: invoked.append("bad")})
        with self.assertRaises(ScopeViolation):
            adapter.save(("/Game/Micro/PCG_Test/Sub", lambda: invoked.append("bad")))
        self.assertEqual(invoked, [])

    def test_plan_rejects_invalid_target_packages_including_map(self):
        for bad_targets in (
            [],
            ["/Game/Micro/PCG_Test", "/Game/Other/Maps/L_Test"],
            ["/Game/Micro/PCG_Test", "/Game/Micro//Bad"],
            ["/Game/Micro/Other"],
        ):
            with self.subTest(target_packages=bad_targets):
                with self.assertRaises(ValueError):
                    run_micro_edit({**_plan(), "target_packages": bad_targets},
                                   capture_baseline=lambda: None, mutate_batch=lambda: None,
                                   readback=lambda: None, accept=lambda *a: True,
                                   save_targeted=lambda: None, rollback=lambda b: None)


class DispatchCoverageTests(unittest.TestCase):
    def test_duplicate_targets_and_missing_save_rejected_before_callbacks(self):
        a = "/Game/Micro/PCG_Test"
        b = "/Game/Micro/Maps/L_Test"
        calls = []
        action = lambda: calls.append("called") or True
        plan = {**_plan(), "target_packages": [a, b]}
        for mutations, saves in (
            ([(a, action), (a.upper().replace("/GAME/", "/Game/"), action)], {a: action}),
            ({a: action, b: action}, {a: action}),
            ({a: action}, [(a, action), (a, action)]),
        ):
            with self.subTest(mutations=mutations, saves=saves):
                with self.assertRaises(ScopeViolation):
                    run_micro_edit(plan, capture_baseline=action,
                                   mutate_batch=mutations, readback=action,
                                   accept=lambda *args: True, save_targeted=saves,
                                   rollback=lambda baseline: True, clock=FakeClock())
        self.assertEqual(calls, [])


class TelemetryAndCompatibilityTests(unittest.TestCase):
    def test_unavailable_distinguished_from_measured_zero(self):
        clock = FakeClock()
        telemetry = MicroTelemetry(clock=clock)
        telemetry.record_mcp(successes=0, failures=0)
        telemetry.record_regeneration(explicit=0)
        telemetry.record("rollbacks", 0)
        telemetry.record("cost_usd", 0.0)
        telemetry.record("input_tokens", 0)
        for field, value in (("mcp_attempts", -1), ("mcp_attempts", True),
                             ("mcp_attempts", 1.5), ("cost_usd", -0.1),
                             ("cost_usd", float("nan")), ("unknown", 1)):
            with self.assertRaises(ValueError):
                telemetry.record(field, value)
        clock.advance(1.25)
        telemetry.finish()
        data = telemetry.to_dict()
        self.assertEqual(data["elapsed_s"], 1.25)
        self.assertEqual(data["mcp_successes"], 0)
        self.assertEqual(data["mcp_failures"], 0)
        self.assertIsNone(data["mcp_attempts"])
        self.assertEqual(data["explicit_regenerations"], 0)
        self.assertIsNone(data["implicit_regenerations"])
        self.assertEqual(data["rollbacks"], 0)
        self.assertEqual(data["cost_usd"], 0.0)
        self.assertEqual(data["input_tokens"], 0)
        self.assertIsNone(data["output_tokens"])
        unavailable = set(data["unavailable"])
        self.assertIn("mcp_attempts", unavailable)
        self.assertIn("implicit_regenerations", unavailable)
        self.assertNotIn("mcp_successes", unavailable)
        self.assertNotIn("cost_usd", unavailable)
        json.dumps(data, sort_keys=True)
        with self.assertRaises(RuntimeError):
            telemetry.record("rollbacks", 1)

    def test_orchestrator_does_not_fabricate_unreported_metrics(self):
        result = run_micro_edit(
            _plan("MICRO"), capture_baseline=lambda: {"z": 100.0},
            mutate_batch=lambda: {"z": 101.0}, readback=lambda: {"z": 101.0},
            accept=lambda baseline, observed, mutation: observed["z"] == baseline["z"] + 1,
            save_targeted=lambda: True,
            rollback=lambda baseline: True, clock=FakeClock(),
        )
        data = result["telemetry"]
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(data["mutations"], 1)
        self.assertEqual(data["scripts"], 1)
        self.assertEqual(data["rollbacks"], 0)
        native = run_micro_edit(
            _plan("MICRO", kind="native_batch"), capture_baseline=lambda: {"z": 100.0},
            mutate_batch=lambda: {"z": 101.0}, readback=lambda: {"z": 101.0},
            accept=lambda baseline, observed, mutation: observed["z"] == baseline["z"] + 1,
            save_targeted=lambda: True,
            rollback=lambda baseline: True, clock=FakeClock(),
        )
        self.assertEqual(native["telemetry"]["scripts"], 0)
        self.assertEqual(native["telemetry"]["mutations"], 1)
        for field in ("mcp_attempts", "mcp_successes", "mcp_failures",
                      "explicit_regenerations", "implicit_regenerations",
                      "input_tokens", "output_tokens", "cost_usd"):
            self.assertIsNone(data[field], field)
            self.assertIn(field, data["unavailable"])

    def test_mode_compatibility_and_industrial_explicit_budget(self):
        self.assertEqual(resolve_mode("MICRO"),
                         {"mode": "MICRO", "target_s": 45.0, "stop_s": 60.0,
                          "hard_deadline": False, "enforcement": ENFORCEMENT})
        self.assertEqual(resolve_mode("FAST")["target_s"], 120.0)
        self.assertEqual(resolve_mode("FAST")["stop_s"], 300.0)
        self.assertEqual(resolve_mode("STANDARD")["target_s"], 600.0)
        self.assertEqual(resolve_mode("STANDARD")["stop_s"], 900.0)
        with self.assertRaises(ValueError):
            resolve_mode("INDUSTRIAL")
        industrial = resolve_mode("INDUSTRIAL", 1000)
        self.assertEqual(industrial["stop_s"], 1000.0)
        self.assertIsNone(industrial["target_s"])
        self.assertFalse(industrial["hard_deadline"])
        for bad in ("UNKNOWN", "", None):
            with self.assertRaises(ValueError):
                resolve_mode(bad)
        for bad_budget in (0, -1, True, float("nan"), float("inf"), "10"):
            with self.assertRaises(ValueError):
                resolve_mode("FAST", bad_budget)

    def test_fast_standard_industrial_execute_same_safe_flow(self):
        for mode, budget in (("FAST", None), ("STANDARD", None), ("INDUSTRIAL", 1000.0)):
            with self.subTest(mode=mode):
                clock = FakeClock()
                result = run_micro_edit(
                    _plan(mode, budget), capture_baseline=lambda: {"z": 100.0},
                    mutate_batch=lambda: {"z": 101.0},
                    readback=lambda: {"z": 101.0},
                    accept=lambda baseline, observed, mutation: observed["z"] == baseline["z"] + 1,
                    save_targeted=lambda: True, rollback=lambda baseline: True,
                    clock=clock,
                )
                self.assertEqual(result["status"], "PASS")
                self.assertEqual(result["mode"], mode)
                self.assertFalse(result["hard_deadline"])

    def test_plan_rejects_unapproved_packages_and_unknown_kind(self):
        with self.assertRaises(ValueError):
            run_micro_edit({**_plan(), "target_package": "/Game/Other/Asset"},
                           capture_baseline=lambda: None, mutate_batch=lambda: None,
                           readback=lambda: None, accept=lambda *a: True,
                           save_targeted=lambda: None, rollback=lambda b: None)
        with self.assertRaises(ValueError):
            run_micro_edit({**_plan(), "allowed_packages": []},
                           capture_baseline=lambda: None, mutate_batch=lambda: None,
                           readback=lambda: None, accept=lambda *a: True,
                           save_targeted=lambda: None, rollback=lambda b: None)
        with self.assertRaises(ValueError):
            run_micro_edit({**_plan(), "kind": "shell"},
                           capture_baseline=lambda: None, mutate_batch=lambda: None,
                           readback=lambda: None, accept=lambda *a: True,
                           save_targeted=lambda: None, rollback=lambda b: None)
        with self.assertRaises(TypeError):
            run_micro_edit([], capture_baseline=lambda: None, mutate_batch=lambda: None,
                           readback=lambda: None, accept=lambda *a: True,
                           save_targeted=lambda: None, rollback=lambda b: None)


if __name__ == "__main__":
    unittest.main()
