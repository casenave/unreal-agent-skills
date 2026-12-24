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


if __name__ == "__main__":
    unittest.main()
