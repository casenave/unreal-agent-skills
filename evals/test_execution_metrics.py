"""Offline tests for completed-operation runtime markers."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/unreal-mcp-workflow/scripts"))
from batch_executor import execute_batch
from execution_metrics import ExecutionMetrics


class ExecutionMetricsTests(unittest.TestCase):
    def test_marker_and_result_attachment_emit_once(self):
        printed = []
        with ExecutionMetrics() as metrics:
            metrics.completed("native_calls", 2)
            metrics.completed("graph_edits")
            result = metrics.into({})
        self.assertEqual(printed, [])
        marker = result["audit_marker"]
        self.assertTrue(marker.startswith("UE_AUDIT_V1 "))
        payload = json.loads(marker.split(" ", 1)[1])
        self.assertEqual(payload["batch_id"], metrics.batch_id)
        counts = payload["counts"]
        self.assertEqual(counts["native_calls"], 2)
        self.assertEqual(counts["graph_edits"], 1)
        with self.assertRaises(RuntimeError):
            metrics.emit(printed.append)
        with self.assertRaises(RuntimeError):
            metrics.into({})

    def test_batch_ids_are_unique_and_result_does_not_overwrite_marker(self):
        first, second = ExecutionMetrics(), ExecutionMetrics()
        self.assertNotEqual(first.batch_id, second.batch_id)
        self.assertIn('"batch_id":"' + first.batch_id + '"', first.marker())
        existing = {"audit_marker": "unrelated existing marker"}
        with self.assertRaises(ValueError):
            first.into(existing)
        self.assertEqual(existing["audit_marker"], "unrelated existing marker")
        self.assertFalse(first.emitted)
        fresh = {}
        first.into(fresh)
        self.assertTrue(first.emitted)
        self.assertIn(first.batch_id, fresh["audit_marker"])

    def test_context_manager_emits_marker_once_without_explicit_emit(self):
        printed = []
        with ExecutionMetrics() as metrics:
            metrics.completed("validations_completed")
            metrics.emit(printed.append)
        self.assertEqual(len(printed), 1)
        self.assertIn('"validations_completed":1', printed[0])

    def test_invalid_counter_and_result_rejected(self):
        metrics = ExecutionMetrics()
        with self.assertRaises(ValueError):
            metrics.completed("unknown")
        with self.assertRaises(ValueError):
            metrics.completed("native_calls", True)
        with self.assertRaises(TypeError):
            metrics.into([])

    def test_batch_executor_attaches_marker_on_partial_failure(self):
        operations = {"a": {"metric": "graph_edits"}, "b": {"depends": ["a"]},
                      "blocked": {"depends": ["missing"]}}
        result = {}
        metrics = ExecutionMetrics()
        with self.assertRaises(ValueError):
            execute_batch(operations, lambda op, done: {"ok": True},
                          lambda op, value: True, metrics, result=result)
        counts = json.loads(result["audit_marker"].split(" ", 1)[1])["counts"]
        self.assertEqual(counts["native_calls"], 2)
        self.assertEqual(counts["graph_edits"], 1)
        self.assertTrue(metrics.emitted)

    def test_record_error_is_bounded_sanitized_and_does_not_count_success(self):
        metrics = ExecutionMetrics()
        metrics.record_error("CompileBlueprint", RuntimeError("secret /Game/private arg"))
        metrics.record_error("/Game/private path", "bad message")
        metrics.record_error("Save", "validation_failed")
        marker = metrics.marker()
        self.assertNotIn("secret", marker)
        self.assertNotIn("/Game/private", marker)
        self.assertNotIn("arg", marker)
        payload = json.loads(marker.split(" ", 1)[1])
        self.assertEqual(payload["errors"], [
            {"operation": "CompileBlueprint", "error": "RuntimeError"},
            {"operation": "unknown", "error": "error"},
            {"operation": "Save", "error": "validation_failed"},
        ])
        self.assertEqual(payload["counts"], dict.fromkeys(ExecutionMetrics.FIELDS, 0))
        self.assertTrue(payload["batch_id"])
        metrics.into({})
        with self.assertRaises(RuntimeError):
            metrics.record_error("Late", "error")

    def test_record_error_cap_and_context_marker(self):
        metrics = ExecutionMetrics()
        for i in range(ExecutionMetrics.MAX_ERRORS + 5):
            metrics.record_error("Op", "error")
        self.assertEqual(len(metrics.errors), ExecutionMetrics.MAX_ERRORS)
        payload = json.loads(metrics.marker().split(" ", 1)[1])
        self.assertEqual(len(payload["errors"]), ExecutionMetrics.MAX_ERRORS)
        self.assertTrue(all(len(e["operation"]) <= ExecutionMetrics.MAX_TOKEN and
                            len(e["error"]) <= ExecutionMetrics.MAX_TOKEN
                            for e in payload["errors"]))
        printed = []
        with ExecutionMetrics() as context:
            context.record_error("Op", "error")
            context.emit(printed.append)
        self.assertEqual(len(printed), 1)
        self.assertIn('"errors":[{"operation":"Op","error":"error"}]', printed[0])

    def test_batch_executor_records_verify_and_invoke_failures_without_masking(self):
        result = {}
        metrics = ExecutionMetrics()
        operations = {"a": {"metric": "graph_edits"}, "b": {"depends": ["a"]}}
        with self.assertRaisesRegex(RuntimeError, "Native operation failed verification: b"):
            execute_batch(operations, lambda op, done: {"ok": True},
                          lambda op, value: not op.get("depends"), metrics, result=result)
        payload = json.loads(result["audit_marker"].split(" ", 1)[1])
        self.assertEqual(payload["errors"],
                         [{"operation": "BatchOperation", "error": "verification_failed"}])
        self.assertEqual(payload["counts"]["native_calls"], 1)
        self.assertEqual(payload["counts"]["graph_edits"], 1)

        result = {}
        metrics = ExecutionMetrics()
        def fail_invoke(op, done):
            raise OSError("private args")
        with self.assertRaisesRegex(OSError, "private args"):
            execute_batch({"a": {}}, fail_invoke, lambda op, value: True,
                          metrics, result=result)
        payload = json.loads(result["audit_marker"].split(" ", 1)[1])
        self.assertEqual(payload["errors"],
                         [{"operation": "BatchOperation", "error": "OSError"}])
        self.assertEqual(payload["counts"]["native_calls"], 0)


if __name__ == "__main__":
    unittest.main()
