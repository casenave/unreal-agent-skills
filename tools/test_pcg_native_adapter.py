"""Offline adapter contract tests; never connects to an Unreal editor."""
import asyncio
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/pcg-graph-composition/scripts"))
sys.path.insert(0, str(ROOT / "skills/unreal-mcp-workflow/scripts"))
from pcg_graph_builder import plan_graph
from pcg_native_adapter import run_native_graph, PCG_TOOLSET
from execution_metrics import ExecutionMetrics

GRAPH = "/Game/Test/Test.Test"
CONTRACTS = {
    "Source": {"parameters": ["count"], "outputs": {"Out": "Point"}, "inputs": {}},
    "Sink": {"parameters": [], "outputs": {}, "inputs": {"In": "Point"}},
}
NODES = {"Source": {"class": "Source", "parameters": {"count": 4}},
         "Sink": {"class": "Sink", "parameters": {}}}
EDGES = [("Source", "Out", "Sink", "In")]


def node(name, native_type, params):
    return {"name": name, "path": GRAPH + ":" + name, "position": "(0, 0)",
            "title": native_type, "bEnabled": True, "comment": "",
            "nodeType": native_type, "paramOverrides": params}


class FakeEditor:
    def __init__(self):
        self.graph = {"name": "Test", "description": "", "nodes": [
            node("Unrelated", "Other", {"keep": True})], "edges": []}
        self.calls = []
        self.failure = None

    async def call(self, full_name, **kw):
        assert full_name.startswith(PCG_TOOLSET + ".")
        name = full_name.rsplit(".", 1)[-1]
        self.calls.append(name)
        if name == "GetGraphStructure":
            assert kw == {"graph": {"refPath": GRAPH}}
            return copy.deepcopy(self.graph)
        if name == "AddNode":
            assert kw["graph"] == {"refPath": GRAPH}
            n = node(kw["nodeName"], kw["nativeNodeType"], json.loads(kw["jsonParams"]))
            n["position"] = f"({kw['xPositionIdx']}, {kw['yPositionIdx']})"
            if self.failure == "wrong_params":
                n["paramOverrides"] = {}
            self.graph["nodes"].append(n)
            if self.failure == "ambiguous":
                raise TimeoutError("write reply lost")
            return {"refPath": n["path"]}
        if name == "ConnectNodePins":
            if self.failure != "missing_edge":
                self.graph["edges"].append({
                    "srcNode": kw["fromNode"]["refPath"].split(":")[-1],
                    "srcPin": kw["fromPinLabel"],
                    "destNode": kw["toNode"]["refPath"].split(":")[-1],
                    "destPin": kw["toPinLabel"],
                })
            if self.failure == "implicit":
                return [{"refPath": GRAPH + ":Implicit"}]
            return []
        raise AssertionError("Unexpected call: " + name)


async def scope(path):
    return path == GRAPH


class NativeAdapterTests(unittest.TestCase):
    def setUp(self):
        self.editor = FakeEditor()

    def run_batch(self, **kw):
        args = dict(planner=plan_graph, metrics=ExecutionMetrics(),
                    owned_graphs={GRAPH}, check_scope=scope)
        args.update(kw)
        nodes = args.pop("nodes", NODES)
        edges = args.pop("edges", EDGES)
        return asyncio.run(run_native_graph(self.editor.call, GRAPH, nodes, edges,
                                            CONTRACTS, **args))

    def apply(self, **kw):
        plan = self.run_batch(**{k: v for k, v in kw.items() if k != "check_scope"})
        self.assertEqual(plan["status"], "dry_run")
        return self.run_batch(expected_digest=plan["plan_digest"], **kw)

    def test_dry_run_only_reads(self):
        r = self.run_batch()
        self.assertEqual(r["status"], "dry_run")
        self.assertEqual(r["planned_edits"], 3)
        self.assertEqual(self.editor.calls, ["GetGraphStructure"])

    def test_verified_and_idempotent(self):
        r = self.apply()
        self.assertEqual(r["status"], "verified")
        self.assertEqual(r["verified_edits"], 3)
        self.assertFalse(r["save_performed"])
        marker = json.loads(r["audit_marker"].split(" ", 1)[1])["counts"]
        self.assertEqual(marker["native_calls"], 6)
        self.assertEqual(marker["graph_edits"], 3)
        self.assertEqual(marker["saves_completed"], 0)
        self.assertEqual(self.editor.graph["nodes"][0], node("Unrelated", "Other", {"keep": True}))
        self.assertEqual(self.run_batch()["planned_edits"], 0)
        self.assertEqual(self.apply()["status"], "verified")
        self.assertEqual(self.editor.calls.count("AddNode"), 2)

    def test_stale_digest_and_unowned(self):
        digest = self.run_batch()["plan_digest"]
        self.editor.graph["description"] = "changed"
        self.assertEqual(self.run_batch(expected_digest=digest)["status"], "blocked")
        self.assertEqual(self.run_batch(owned_graphs=set())["status"], "blocked")
        self.assertNotIn("AddNode", self.editor.calls)

    def test_scope_and_budget_required(self):
        self.assertEqual(self.apply(check_scope=None)["status"], "blocked")
        self.assertEqual(self.run_batch(max_edits=2)["status"], "blocked")
        self.assertNotIn("AddNode", self.editor.calls)

    def test_scope_change_rechecked(self):
        async def change(path):
            self.editor.graph["description"] = "concurrent change"
            return True
        self.assertEqual(self.apply(check_scope=change)["status"], "blocked")
        self.assertNotIn("AddNode", self.editor.calls)

    def test_invalid_inputs_before_write(self):
        for edges in (EDGES * 2, [("Source", "Wrong", "Sink", "In")]):
            self.assertEqual(self.run_batch(edges=edges)["status"], "blocked")
        self.assertEqual(self.run_batch(nodes={**NODES, "source": NODES["Source"]})["status"], "blocked")
        self.assertNotIn("AddNode", self.editor.calls)

    def test_partial_write_never_retried(self):
        self.editor.failure = "ambiguous"
        r = self.apply()
        self.assertEqual(r["status"], "needs_readback")
        self.assertEqual(r["write_attempts"], 1)
        self.assertEqual(r["verified_edits"], 0)
        self.assertEqual(self.editor.calls.count("AddNode"), 1)
        self.assertNotIn("ConnectNodePins", self.editor.calls)

    def test_implicit_conversion_stops(self):
        self.editor.failure = "implicit"
        r = self.apply()
        self.assertEqual(r["status"], "needs_readback")
        self.assertEqual(r["verified_edits"], 0)

    def test_wrong_params_or_missing_edge_not_verified(self):
        for failure in ("wrong_params", "missing_edge"):
            with self.subTest(failure=failure):
                self.editor = FakeEditor()
                self.editor.failure = failure
                self.assertEqual(self.apply()["status"], "needs_readback")

    def test_explicit_positions(self):
        r = self.apply(positions={"Source": (-200, 300), "Sink": (100, 300)})
        self.assertEqual(r["status"], "verified")
        self.assertEqual(next(n["position"] for n in self.editor.graph["nodes"] if n["name"] == "Source"), "(-200, 300)")

    def test_existing_mismatch_with_new_edge_blocked_for_pin_safety(self):
        self.editor.graph["nodes"].append(node("Source", "Source", {"count": 5}))
        result = self.run_batch()
        self.assertEqual(result["status"], "blocked")
        self.assertIn("pin interface", result["error"])
        self.assertNotIn("AddNode", self.editor.calls)
        self.assertNotIn("UpdateNode", self.editor.calls)


if __name__ == "__main__":
    unittest.main()
