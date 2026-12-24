"""Offline PCG composition tests, collected by existing portable-catalog CI."""
import asyncio
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
# Also run the original adapter regression suite under existing CI discovery.
from test_pcg_native_adapter import NativeAdapterTests, FakeEditor, GRAPH, node, scope
from pcg_graph_builder import plan_graph
from pcg_native_adapter import run_native_graph, read_subgraph_asset
from execution_metrics import ExecutionMetrics

ASSET = "/PCGPrimitives/Spawn/Spawn.Spawn"
OTHER = "/Game/Other/Spawn.Spawn"
CLASS = "Subgraph:" + ASSET
SCHEMA = {
    "name": "Spawn",
    "graphParamsSchema": json.dumps({"seed": {"type": "integer"},
                                    "density": {"type": "number"}}),
    "inputPins": [{"name": "In", "type": "Any"}],
    "outputPins": [{"name": "Out", "type": "Any"}],
}
NODES = {"One": {"class": CLASS, "parameters": {"seed": 42}},
         "Two": {"class": CLASS, "parameters": {"seed": 43}}}
EDGES = [("One", "Out", "Two", "In")]


class Editor(FakeEditor):
    def __init__(self):
        super().__init__()
        self.references = {}
        self.schema = copy.deepcopy(SCHEMA)

    async def call(self, full_name, **kw):
        name = full_name.rsplit(".", 1)[-1]
        if name == "GetGraphSchema":
            self.calls.append(name)
            assert kw == {"graph": {"refPath": ASSET}}
            return copy.deepcopy(self.schema)
        if name == "AddSubgraphNode":
            self.calls.append(name)
            assert kw["graph"] == {"refPath": GRAPH}
            assert kw["subGraphForNode"] == {"refPath": ASSET}
            n = node(kw["nodeName"], "Subgraph(Spawn)", json.loads(kw["jsonParams"]))
            n["position"] = f"({kw['xPositionIdx']}, {kw['yPositionIdx']})"
            self.graph["nodes"].append(n)
            self.references[n["path"]] = OTHER if self.failure == "wrong_ref" else ASSET
            return {"refPath": n["path"]}
        return await super().call(full_name, **kw)

    def read_asset(self, node_path):
        return self.references[node_path]


class SubgraphTests(unittest.TestCase):
    def setUp(self):
        self.editor = Editor()

    def run_batch(self, **kw):
        args = dict(planner=plan_graph, metrics=ExecutionMetrics(),
                    owned_graphs={GRAPH}, check_scope=scope,
                    subgraph_reader=self.editor.read_asset)
        args.update(kw)
        nodes = args.pop("nodes", NODES)
        edges = args.pop("edges", EDGES)
        return asyncio.run(run_native_graph(self.editor.call, GRAPH, nodes, edges, {}, **args))

    def apply(self, **kw):
        plan = self.run_batch(**{k: v for k, v in kw.items() if k != "check_scope"})
        self.assertEqual(plan["status"], "dry_run", plan)
        return self.run_batch(expected_digest=plan["plan_digest"], **kw)

    def test_one_schema_for_two_instances_and_idempotence(self):
        plan = self.run_batch()
        self.assertEqual(plan["status"], "dry_run", plan)
        self.assertEqual(plan["subgraph_interfaces"], 1)
        self.assertEqual(self.editor.calls.count("GetGraphSchema"), 1)
        result = self.run_batch(expected_digest=plan["plan_digest"])
        self.assertEqual(result["status"], "verified", result)
        self.assertEqual(result["verified_edits"], 3)
        self.assertEqual(self.editor.calls.count("AddSubgraphNode"), 2)
        self.assertNotIn("AddNode", self.editor.calls)
        self.assertEqual(self.run_batch()["planned_edits"], 0)
        self.assertEqual(self.apply()["status"], "verified")
        self.assertEqual(self.editor.calls.count("AddSubgraphNode"), 2)

    def test_exact_asset_identity_not_display_name(self):
        self.editor.graph["nodes"].append(node("One", "Subgraph(Spawn)", {"seed": 42}))
        self.editor.references[GRAPH + ":One"] = OTHER
        result = self.run_batch()
        self.assertEqual(result["status"], "blocked")
        self.assertNotIn("AddSubgraphNode", self.editor.calls)

    def test_wrong_new_reference_stops_before_edges(self):
        self.editor.failure = "wrong_ref"
        result = self.apply()
        self.assertEqual(result["status"], "needs_readback", result)
        self.assertEqual(result["verified_edits"], 0)
        self.assertNotIn("ConnectNodePins", self.editor.calls)

    def test_changed_schema_invalidates_review(self):
        plan = self.run_batch()
        self.editor.schema["graphParamsSchema"] = json.dumps({"seed": {"type": "integer", "default": 1}})
        result = self.run_batch(expected_digest=plan["plan_digest"])
        self.assertEqual(result["status"], "blocked")
        self.assertNotIn("AddSubgraphNode", self.editor.calls)

    def test_scope_schema_change_blocks(self):
        async def change(path):
            self.editor.schema["graphParamsSchema"] = json.dumps({"seed": {"type": "integer", "default": 3}})
            return True
        self.assertEqual(self.apply(check_scope=change)["status"], "blocked")
        self.assertNotIn("AddSubgraphNode", self.editor.calls)

    def test_unknown_type_and_pin_block(self):
        for nodes, edges in [
            ({"One": {"class": CLASS, "parameters": {"seed": True}}}, []),
            ({"One": {"class": CLASS, "parameters": {"missing": 1}}}, []),
            (NODES, [("One", "Out", "Two", "Missing")]),
            ({"One": {"class": "Subgraph(Spawn)", "parameters": {}}}, []),
            ({"One": {"class": "Subgraph:" + GRAPH, "parameters": {}}}, []),
        ]:
            with self.subTest(nodes=nodes, edges=edges):
                self.assertEqual(self.run_batch(nodes=nodes, edges=edges)["status"], "blocked")
        self.assertNotIn("AddSubgraphNode", self.editor.calls)

    def test_reader_required(self):
        self.assertEqual(self.run_batch(subgraph_reader=None)["status"], "blocked")

    def test_reflected_reader_rejects_override(self):
        class Graph:
            def get_path_name(self):
                return ASSET

        class Instance:
            def get_editor_property(self, key):
                assert key == "graph"
                return Graph()

        class Settings:
            override = None
            def get_editor_property(self, key):
                return {"subgraph_instance": Instance(), "subgraph_override": self.override}[key]

        settings = Settings()
        class Node:
            def get_path_name(self):
                return GRAPH + ":One"

            def get_settings(self):
                return settings

        class Unreal:
            PCGNode = Node
            PCGGraph = Graph
            PCGSubgraphSettings = Settings
            @staticmethod
            def find_object(outer, path, cls, follow_redirectors):
                assert not follow_redirectors
                return Node()

        self.assertEqual(read_subgraph_asset(Unreal, GRAPH + ":One"), ASSET)
        settings.override = Graph()
        with self.assertRaises(ValueError):
            read_subgraph_asset(Unreal, GRAPH + ":One")


if __name__ == "__main__":
    unittest.main()
