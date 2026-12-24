"""Offline declarative PCG reconciliation tests; never connects to Unreal."""
import asyncio
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/pcg-graph-composition/scripts"))
sys.path.insert(0, str(ROOT / "skills/unreal-mcp-workflow/scripts"))
from pcg_graph_builder import plan_graph, order_operations
from pcg_native_adapter import run_native_graph, PCG_TOOLSET
from execution_metrics import ExecutionMetrics

GRAPH = "/Game/Test/Test.Test"
ASSET = "/PCGPrimitives/Spawn/Spawn.Spawn"
OTHER_ASSET = "/Game/Other/Spawn.Spawn"
SUBGRAPH = "Subgraph:" + ASSET
OTHER_SUBGRAPH = "Subgraph:" + OTHER_ASSET
CONTRACTS = {
    "Source": {"parameters": ["count", "scale"],
               "outputs": {"Out": "Point", "Out2": "Point"}, "inputs": {}},
    "Sink": {"parameters": ["mode"], "outputs": {},
             "inputs": {"In": "Point", "In2": "Point"}},
    "Other": {"parameters": ["keep"], "outputs": {}, "inputs": {}},
}
SUBGRAPH_SCHEMA = {
    "name": "Spawn",
    "graphParamsSchema": json.dumps({"seed": {"type": "integer"},
                                    "density": {"type": "number"}}),
    "inputPins": [{"name": "In", "type": "Point"}],
    "outputPins": [{"name": "Out", "type": "Point"}],
}


def node(name, native_type, params, position="(0, 0)", title=None):
    return {"name": name, "path": GRAPH + ":" + name, "position": position,
            "title": title or native_type, "bEnabled": True, "comment": "",
            "nodeType": native_type, "paramOverrides": dict(params)}


def edge(src, out, dst, inp):
    return {"srcNode": src, "srcPin": out, "destNode": dst, "destPin": inp}


class ReconciliationEditor:
    def __init__(self):
        self.graph = {"name": "Test", "description": "baseline", "nodes": [
            node("Unrelated", "Other", {"keep": True}, "(900, 900)")],
            "edges": []}
        self.calls = []
        self.references = {}
        self.schema = copy.deepcopy(SUBGRAPH_SCHEMA)
        self.failure = None
        self.update_calls = []
        self.position_calls = []
        self.disconnect_calls = []
        self.remove_calls = []
        self.add_calls = []

    def find(self, ref):
        name = ref["refPath"].split(":")[-1]
        for item in self.graph["nodes"]:
            if item["name"] == name:
                return item
        raise KeyError("Missing node: " + name)

    def path(self, name):
        return GRAPH + ":" + name

    async def call(self, full_name, **kw):
        assert full_name.startswith(PCG_TOOLSET + ".")
        name = full_name.rsplit(".", 1)[-1]
        self.calls.append(name)
        if name == "GetGraphStructure":
            assert kw == {"graph": {"refPath": GRAPH}}
            return copy.deepcopy(self.graph)
        if name == "GetGraphSchema":
            assert kw == {"graph": {"refPath": ASSET}}
            return copy.deepcopy(self.schema)
        if name in ("AddNode", "AddSubgraphNode"):
            assert kw["graph"] == {"refPath": GRAPH}
            self.add_calls.append((name, copy.deepcopy(kw)))
            if name == "AddSubgraphNode":
                assert kw["subGraphForNode"] == {"refPath": ASSET}
                native = "Subgraph(Spawn)"
                params = json.loads(kw["jsonParams"])
                item = node(kw["nodeName"], native, params)
                item["position"] = f"({kw['xPositionIdx']}, {kw['yPositionIdx']})"
                self.graph["nodes"].append(item)
                self.references[item["path"]] = (
                    OTHER_ASSET if self.failure == "wrong_ref" else ASSET)
            else:
                item = node(kw["nodeName"], kw["nativeNodeType"],
                            json.loads(kw["jsonParams"]))
                item["position"] = f"({kw['xPositionIdx']}, {kw['yPositionIdx']})"
                if self.failure == "wrong_params":
                    item["paramOverrides"] = {}
                self.graph["nodes"].append(item)
            if self.failure == "side_effect":
                next(n for n in self.graph["nodes"]
                     if n["name"] == "Unrelated")["comment"] = "corrupted"
            if self.failure == "ambiguous_add":
                raise TimeoutError("write reply lost")
            return {"refPath": item["path"]}
        if name == "UpdateNode":
            target = self.find(kw["node"])
            self.update_calls.append(copy.deepcopy(kw))
            if self.failure == "update_raises":
                raise TimeoutError("update reply lost")
            if self.failure == "update_false":
                return False
            if self.failure != "update_ignores":
                target["paramOverrides"].update(json.loads(kw.get("jsonParams", "{}")))
            if kw.get("nodeTitle"):
                target["title"] = kw["nodeTitle"]
            if self.failure == "update_drop_edge":
                self.graph["edges"] = [e for e in self.graph["edges"]
                                       if e["srcNode"] != target["name"]
                                       and e["destNode"] != target["name"]]
            return True
        if name == "RepositionNode":
            target = self.find(kw["node"])
            self.position_calls.append(copy.deepcopy(kw))
            if self.failure == "reposition_false":
                return False
            target["position"] = f"({kw['xPositionIdx']}, {kw['yPositionIdx']})"
            return True
        if name == "DisconnectNodePins":
            src = kw["fromNode"]["refPath"].split(":")[-1]
            dst = kw["toNode"]["refPath"].split(":")[-1]
            self.disconnect_calls.append(copy.deepcopy(kw))
            if self.failure == "disconnect_raises":
                raise TimeoutError("disconnect reply lost")
            if self.failure == "disconnect_false":
                return False
            self.graph["edges"] = [
                e for e in self.graph["edges"]
                if not (e["srcNode"] == src and e["srcPin"] == kw["fromPinLabel"]
                        and e["destNode"] == dst and e["destPin"] == kw["toPinLabel"])]
            return True
        if name == "RemoveNode":
            target = self.find(kw["node"])
            assert kw["graph"] == {"refPath": GRAPH}
            self.remove_calls.append(copy.deepcopy(kw))
            if self.failure == "remove_false":
                return False
            if self.failure == "remove_raises":
                raise TimeoutError("remove reply lost")
            self.graph["nodes"] = [n for n in self.graph["nodes"]
                                   if n["name"] != target["name"]]
            self.graph["edges"] = [e for e in self.graph["edges"]
                                   if e["srcNode"] != target["name"]
                                   and e["destNode"] != target["name"]]
            return True
        if name == "ConnectNodePins":
            src = kw["fromNode"]["refPath"].split(":")[-1]
            dst = kw["toNode"]["refPath"].split(":")[-1]
            if self.failure == "connect_raises":
                raise TimeoutError("connect reply lost")
            if self.failure == "implicit":
                return [{"refPath": self.path("Implicit")}]
            if self.failure != "missing_edge":
                self.graph["edges"].append(edge(src, kw["fromPinLabel"],
                                                dst, kw["toPinLabel"]))
            return []
        raise AssertionError("Unexpected call: " + name)

    def read_asset(self, node_path):
        return self.references[node_path]


async def scope(path):
    return path == GRAPH


def node_spec(cls, **parameters):
    return {"class": cls, "parameters": parameters}


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.editor = ReconciliationEditor()

    def run_batch(self, nodes, edges, **kw):
        contracts = kw.pop("contracts", CONTRACTS)
        args = dict(planner=plan_graph, metrics=ExecutionMetrics(),
                    owned_graphs={GRAPH}, check_scope=scope,
                    subgraph_reader=self.editor.read_asset)
        args.update(kw)
        return asyncio.run(run_native_graph(
            self.editor.call, GRAPH, nodes, edges,
            copy.deepcopy(contracts), **args))

    def apply(self, nodes, edges, **kw):
        plan = self.run_batch(nodes, edges,
                              **{k: v for k, v in kw.items() if k != "check_scope"})
        self.assertEqual(plan["status"], "dry_run", plan)
        return self.run_batch(nodes, edges, expected_digest=plan["plan_digest"], **kw)

    def seed_source_sink(self, count=5, scale=2, extra_node=False):
        self.editor.graph["nodes"].extend([
            node("Source", "Source", {"count": count, "scale": scale}),
            node("Sink", "Sink", {"mode": "A"}),
        ])
        self.editor.graph["edges"].append(edge("Source", "Out", "Sink", "In"))
        if extra_node:
            self.editor.graph["nodes"].append(
                node("Old", "Source", {"count": 1}, "(300, 300)"))

    def test_patch_mode_update_parameters_is_minimal_and_idempotent(self):
        self.seed_source_sink()
        desired = {
            "Source": node_spec("Source", count=4, scale=2),
            "Sink": node_spec("Sink", mode="A"),
        }
        edges = [("Source", "Out", "Sink", "In")]
        plan = self.run_batch(desired, edges)
        self.assertEqual(plan["status"], "dry_run", plan)
        self.assertEqual(plan["planned_edits"], 1)
        self.assertEqual(plan["update_nodes"], 1)
        self.assertEqual(plan["add_nodes"], 0)
        self.assertEqual(plan["connect_edges"], 0)
        self.assertEqual(plan["destructive_edits"], 0)
        self.assertEqual(plan["changes"][0]["kind"], "update_node")
        self.assertEqual(plan["changes"][0]["parameters"], {"count": 4})
        self.assertNotIn("UpdateNode", self.editor.calls)
        result = self.run_batch(desired, edges, expected_digest=plan["plan_digest"])
        self.assertEqual(result["status"], "verified", result)
        self.assertEqual(result["verified_edits"], 1)
        # UpdateNode receives only changed keys; fake merges as native patch does.
        self.assertEqual(len(self.editor.update_calls), 1)
        self.assertEqual(json.loads(self.editor.update_calls[0]["jsonParams"]),
                         {"count": 4})
        self.assertNotIn("nodeTitle", self.editor.update_calls[0])
        source = next(n for n in self.editor.graph["nodes"] if n["name"] == "Source")
        self.assertEqual(source["paramOverrides"], {"count": 4, "scale": 2})
        self.assertEqual(self.run_batch(desired, edges)["planned_edits"], 0)
        self.assertEqual(self.run_batch(desired, edges)["changes"], [])
        unchanged = next(n for n in self.editor.graph["nodes"] if n["name"] == "Unrelated")
        self.assertEqual(unchanged["comment"], "")
        self.assertEqual(unchanged["position"], "(900, 900)")

    def test_reposition_existing_node_and_idempotence(self):
        self.seed_source_sink()
        desired = {
            "Source": node_spec("Source", count=5, scale=2),
            "Sink": node_spec("Sink", mode="A"),
        }
        edges = [("Source", "Out", "Sink", "In")]
        positions = {"Source": (120, -80)}
        plan = self.run_batch(desired, edges, positions=positions)
        self.assertEqual(plan["status"], "dry_run", plan)
        self.assertEqual(plan["planned_edits"], 1)
        self.assertEqual(plan["reposition_nodes"], 1)
        self.assertEqual(plan["changes"][0]["kind"], "reposition_node")
        self.assertEqual(plan["changes"][0]["position"], [120, -80])
        self.assertNotIn("RepositionNode", self.editor.calls)
        result = self.run_batch(desired, edges, positions=positions,
                                expected_digest=plan["plan_digest"])
        self.assertEqual(result["status"], "verified", result)
        self.assertEqual(len(self.editor.position_calls), 1)
        self.assertEqual(self.editor.position_calls[0]["xPositionIdx"], 120)
        source = next(n for n in self.editor.graph["nodes"] if n["name"] == "Source")
        self.assertEqual(source["position"], "(120, -80)")
        self.assertEqual(self.run_batch(desired, edges, positions=positions)["planned_edits"], 0)

    def test_explicit_edge_removal_and_replacement_order(self):
        self.seed_source_sink()
        self.editor.graph["nodes"].append(node("Sink2", "Sink", {"mode": "B"}))
        desired = {
            "Source": node_spec("Source", count=5, scale=2),
            "Sink": node_spec("Sink", mode="A"),
            "Sink2": node_spec("Sink", mode="B"),
        }
        plan = self.run_batch(desired, [("Source", "Out", "Sink2", "In")],
                              remove_edges=[("Source", "Out", "Sink", "In")])
        self.assertEqual(plan["status"], "dry_run", plan)
        self.assertEqual(plan["planned_edits"], 2)
        self.assertEqual(plan["remove_edges"], 1)
        self.assertEqual(plan["connect_edges"], 1)
        self.assertEqual([c["kind"] for c in plan["changes"]],
                         ["remove_edge", "connect"])
        self.assertTrue(plan["changes"][0]["destructive"])
        result = self.run_batch(desired, [("Source", "Out", "Sink2", "In")],
                                remove_edges=[("Source", "Out", "Sink", "In")],
                                expected_digest=plan["plan_digest"])
        self.assertEqual(result["status"], "verified", result)
        self.assertLess(self.editor.calls.index("DisconnectNodePins"),
                        self.editor.calls.index("ConnectNodePins"))
        self.assertEqual(self.editor.graph["edges"],
                         [edge("Source", "Out", "Sink2", "In")])
        self.assertEqual(self.run_batch(
            desired, [("Source", "Out", "Sink2", "In")],
            remove_edges=[("Source", "Out", "Sink", "In")])["planned_edits"], 0)

    def test_explicit_node_removal_disconnects_first(self):
        self.seed_source_sink(extra_node=True)
        self.editor.graph["edges"].append(edge("Old", "Out", "Sink", "In2"))
        desired = {
            "Source": node_spec("Source", count=5, scale=2),
            "Sink": node_spec("Sink", mode="A"),
        }
        edges = [("Source", "Out", "Sink", "In")]
        plan = self.run_batch(desired, edges, remove_nodes=["Old"])
        self.assertEqual(plan["status"], "dry_run", plan)
        self.assertEqual(plan["planned_edits"], 2)
        self.assertEqual(plan["remove_nodes"], 1)
        self.assertEqual(plan["remove_edges"], 1)
        self.assertEqual(plan["destructive_edits"], 2)
        self.assertEqual([c["kind"] for c in plan["changes"]],
                         ["remove_edge", "remove_node"])
        self.assertTrue(all(c["destructive"] for c in plan["changes"][:2]))
        result = self.run_batch(desired, edges, remove_nodes=["Old"],
                                expected_digest=plan["plan_digest"])
        self.assertEqual(result["status"], "verified", result)
        self.assertLess(self.editor.calls.index("DisconnectNodePins"),
                        self.editor.calls.index("RemoveNode"))
        self.assertNotIn("Old", [n["name"] for n in self.editor.graph["nodes"]])
        self.assertEqual(self.editor.graph["edges"],
                         [edge("Source", "Out", "Sink", "In")])
        # Explicit removal of a now-absent node is idempotent.
        self.assertEqual(self.run_batch(desired, edges, remove_nodes=["Old"])["planned_edits"], 0)

    def test_managed_scope_preserves_outside_content(self):
        self.editor.graph["nodes"].extend([
            node("OutA", "Source", {"count": 1}),
            node("OutB", "Sink", {"mode": "X"}),
            node("ManagedA", "Source", {"count": 2}),
            node("ManagedB", "Sink", {"mode": "Y"}),
        ])
        self.editor.graph["edges"].extend([
            edge("OutA", "Out", "OutB", "In"),
            edge("ManagedA", "Out", "ManagedB", "In"),
        ])
        plan = self.run_batch({}, [], mode="managed_scope",
                              scope=["ManagedA", "ManagedB"])
        self.assertEqual(plan["status"], "dry_run", plan)
        self.assertEqual(plan["mode"], "managed_scope")
        self.assertEqual(plan["managed_scope"], ["ManagedA", "ManagedB"])
        self.assertEqual(plan["remove_nodes"], 2)
        self.assertEqual(plan["remove_edges"], 1)
        self.assertEqual(plan["planned_edits"], 3)
        result = self.run_batch({}, [], mode="managed_scope",
                                scope=["ManagedA", "ManagedB"],
                                expected_digest=plan["plan_digest"])
        self.assertEqual(result["status"], "verified", result)
        names = {n["name"] for n in self.editor.graph["nodes"]}
        self.assertEqual(names, {"Unrelated", "OutA", "OutB"})
        self.assertEqual(self.editor.graph["edges"], [edge("OutA", "Out", "OutB", "In")])
        # Persisted scope names absent from graph are a no-op on replay.
        replay = self.run_batch({}, [], mode="managed_scope",
                                scope=["ManagedA", "ManagedB"])
        self.assertEqual(replay["planned_edits"], 0)

    def test_managed_scope_updates_and_adds_but_never_deletes_outside(self):
        self.seed_source_sink()
        self.editor.graph["nodes"].append(node("KeepOutside", "Source", {"count": 7}))
        desired = {
            "Source": node_spec("Source", count=3, scale=2),
            "Sink": node_spec("Sink", mode="A"),
            "NewSub": node_spec(SUBGRAPH, seed=9),
        }
        edges = [("Source", "Out", "Sink", "In"),
                 ("NewSub", "Out", "Sink", "In2")]
        plan = self.run_batch(desired, edges, mode="managed_scope",
                              scope=["Source", "Sink", "NewSub"])
        self.assertEqual(plan["status"], "dry_run", plan)
        self.assertEqual(plan["update_nodes"], 1)
        self.assertEqual(plan["add_nodes"], 1)
        self.assertEqual(plan["connect_edges"], 1)
        # Source is updated and not an endpoint of a new connection, so allowed.
        self.assertEqual(plan["planned_edits"], 3)
        result = self.run_batch(desired, edges, mode="managed_scope",
                                scope=["Source", "Sink", "NewSub"],
                                expected_digest=plan["plan_digest"])
        self.assertEqual(result["status"], "verified", result)
        names = {n["name"] for n in self.editor.graph["nodes"]}
        self.assertIn("KeepOutside", names)
        self.assertIn("Unrelated", names)
        self.assertEqual(self.editor.references[self.editor.path("NewSub")], ASSET)
        self.assertEqual(self.run_batch(desired, edges, mode="managed_scope",
                                        scope=["Source", "Sink", "NewSub"])["planned_edits"], 0)

    def test_node_type_or_subgraph_asset_replacement_rejected(self):
        self.editor.graph["nodes"].append(node("One", "Source", {"count": 1}))
        for desired_class in ("Sink", SUBGRAPH):
            with self.subTest(desired_class=desired_class):
                result = self.run_batch(
                    {"One": node_spec(desired_class, **( {"seed": 1} if desired_class == SUBGRAPH else {"mode": "A"}))},
                    [])
                self.assertEqual(result["status"], "blocked", result)
                self.assertIn("replacement", result["error"])
                self.assertNotIn("UpdateNode", self.editor.calls)
                self.assertNotIn("RemoveNode", self.editor.calls)
        # Exact same display name but different subgraph asset is not equal.
        self.editor.graph["nodes"] = [
            node("One", "Subgraph(Spawn)", {"seed": 1})]
        self.editor.references[self.editor.path("One")] = OTHER_ASSET
        result = self.run_batch({"One": node_spec(SUBGRAPH, seed=1)}, [])
        self.assertEqual(result["status"], "blocked", result)
        self.assertIn("replacement", result["error"])
        self.assertNotIn("UpdateNode", self.editor.calls)

    def test_parameter_reset_rejected_explicitly(self):
        self.seed_source_sink()
        # Omitting an existing override would implicitly reset it.
        result = self.run_batch(
            {"Source": node_spec("Source", count=4),
             "Sink": node_spec("Sink", mode="A")},
            [("Source", "Out", "Sink", "In")])
        self.assertEqual(result["status"], "blocked", result)
        self.assertIn("reset", result["error"].lower())
        self.assertNotIn("UpdateNode", self.editor.calls)
        # Explicit reset request is also rejected because UpdateNode only patches.
        result = self.run_batch(
            {"Source": node_spec("Source", count=5, scale=2),
             "Sink": node_spec("Sink", mode="A")},
            [("Source", "Out", "Sink", "In")],
            reset_parameters={"Source": ["count"]})
        self.assertEqual(result["status"], "blocked", result)
        self.assertIn("reset", result["error"].lower())
        self.assertNotIn("UpdateNode", self.editor.calls)

    def test_parameter_update_with_new_connection_blocked_for_pin_safety(self):
        self.seed_source_sink()
        self.editor.graph["edges"] = []
        desired = {
            "Source": node_spec("Source", count=4, scale=2),
            "Sink": node_spec("Sink", mode="A"),
        }
        result = self.run_batch(desired, [("Source", "Out", "Sink", "In")])
        self.assertEqual(result["status"], "blocked", result)
        self.assertIn("pin interface", result["error"])
        self.assertNotIn("UpdateNode", self.editor.calls)
        self.assertNotIn("ConnectNodePins", self.editor.calls)

    def test_stale_plan_rejected_for_manifest_and_control_changes(self):
        self.seed_source_sink()
        desired = {
            "Source": node_spec("Source", count=5, scale=2),
            "Sink": node_spec("Sink", mode="A"),
        }
        edges = [("Source", "Out", "Sink", "In")]
        plan = self.run_batch(desired, edges, positions={"Source": (10, 10)})
        digest = plan["plan_digest"]
        changed = copy.deepcopy(desired)
        changed["Source"]["parameters"]["count"] = 99
        self.assertEqual(self.run_batch(changed, edges,
                                        expected_digest=digest,
                                        positions={"Source": (10, 10)})["status"], "blocked")
        self.editor.graph["description"] = "concurrent change"
        result = self.run_batch(desired, edges, expected_digest=digest,
                                positions={"Source": (10, 10)})
        self.assertEqual(result["status"], "blocked", result)
        self.assertNotIn("UpdateNode", self.editor.calls)
        self.assertNotIn("RepositionNode", self.editor.calls)

    def test_invalid_dependencies_rejected_before_mutation(self):
        self.seed_source_sink()
        with self.assertRaises(ValueError):
            order_operations({"b": {"depends": ["missing"]}})
        with self.assertRaises(ValueError):
            order_operations({"a": {"depends": ["b"]}, "b": {"depends": ["a"]}})
        bad_plans = [
            lambda *a, **kw: {"edge:0": {"kind": "connect",
                                          "edge": ("Source", "Out", "Sink", "In"),
                                          "depends": ["node:Missing"]}},
            lambda *a, **kw: {"remove_node:Old": {
                "kind": "remove_node", "key": "Old", "depends": []}},
        ]
        self.editor.graph["nodes"].append(node("Old", "Source", {"count": 1}))
        self.editor.graph["edges"].append(edge("Old", "Out", "Sink", "In2"))
        for planner in bad_plans:
            with self.subTest(planner=planner):
                result = self.run_batch(
                    {"Source": node_spec("Source", count=5, scale=2),
                     "Sink": node_spec("Sink", mode="A")},
                    [("Source", "Out", "Sink", "In")], planner=planner)
                self.assertEqual(result["status"], "blocked", result)
                self.assertNotIn("ConnectNodePins", self.editor.calls)
                self.assertNotIn("RemoveNode", self.editor.calls)

    def test_unexpected_pin_change_side_effect_never_verified(self):
        self.seed_source_sink()
        desired = {
            "Source": node_spec("Source", count=4, scale=2),
            "Sink": node_spec("Sink", mode="A"),
        }
        edges = [("Source", "Out", "Sink", "In")]
        plan = self.run_batch(desired, edges)
        self.editor.failure = "update_drop_edge"
        result = self.run_batch(desired, edges, expected_digest=plan["plan_digest"])
        self.assertEqual(result["status"], "needs_readback", result)
        self.assertEqual(result["verified_edits"], 0)
        self.assertEqual(result["write_attempts"], 1)

    def test_failed_and_partial_batches_report_completed_and_attempted(self):
        self.seed_source_sink()
        desired = {
            "Source": node_spec("Source", count=5, scale=2),
            "Sink": node_spec("Sink", mode="A"),
            "New": node_spec("Source", count=1, scale=1),
        }
        edges = [("Source", "Out", "Sink", "In"),
                 ("New", "Out", "Sink", "In2")]
        plan = self.run_batch(desired, edges)
        self.assertEqual(plan["planned_edits"], 2)
        self.editor.failure = "connect_raises"
        metrics = ExecutionMetrics()
        result = self.run_batch(desired, edges, expected_digest=plan["plan_digest"],
                                metrics=metrics)
        self.assertEqual(result["status"], "needs_readback", result)
        self.assertEqual(result["verified_edits"], 0)
        self.assertEqual(result["write_attempts"], 2)
        self.assertEqual(result["completed_operation_count"], 1)
        self.assertEqual(result["completed_operations"], ["node:New"])
        self.assertEqual(result["attempted_operations"], ["node:New", "edge:1"])
        self.assertEqual(metrics.counts["graph_edits"], 0)
        self.assertEqual(metrics.counts["native_calls"], 3)
        # Only the completed native AddNode + successful reads count.
        marker = json.loads(result["audit_marker"].split(" ", 1)[1])["counts"]
        self.assertEqual(marker["graph_edits"], 0)
        self.assertEqual(marker["native_calls"], 3)
        # No blind retry: the failed ConnectNodePins was attempted exactly once.
        self.assertEqual(self.editor.calls.count("ConnectNodePins"), 1)

    def test_successful_reconciliation_instrumentation(self):
        self.seed_source_sink()
        desired = {
            "Source": node_spec("Source", count=4, scale=2),
            "Sink": node_spec("Sink", mode="A"),
        }
        edges = [("Source", "Out", "Sink", "In")]
        positions = {"Source": (10, 20)}
        plan = self.run_batch(desired, edges, positions=positions)
        metrics = ExecutionMetrics()
        result = self.run_batch(desired, edges, positions=positions,
                                expected_digest=plan["plan_digest"], metrics=metrics)
        self.assertEqual(result["status"], "verified", result)
        self.assertEqual(result["verified_edits"], 2)
        self.assertEqual(metrics.counts["native_calls"], 5)
        self.assertEqual(metrics.counts["graph_edits"], 2)
        self.assertEqual(metrics.counts["saves_completed"], 0)
        marker = json.loads(result["audit_marker"].split(" ", 1)[1])["counts"]
        self.assertEqual(marker, metrics.counts)

    def test_destructive_failure_stops_without_retry_or_success_count(self):
        self.seed_source_sink()
        self.editor.graph["nodes"].append(node("Old", "Source", {"count": 1}))
        self.editor.graph["edges"].append(edge("Old", "Out", "Sink", "In2"))
        desired = {
            "Source": node_spec("Source", count=5, scale=2),
            "Sink": node_spec("Sink", mode="A"),
        }
        edges = [("Source", "Out", "Sink", "In")]
        plan = self.run_batch(desired, edges, remove_nodes=["Old"])
        self.editor.failure = "disconnect_false"
        result = self.run_batch(desired, edges, remove_nodes=["Old"],
                                expected_digest=plan["plan_digest"])
        self.assertEqual(result["status"], "needs_readback", result)
        self.assertEqual(result["write_attempts"], 1)
        self.assertEqual(result["completed_operation_count"], 0)
        self.assertEqual(result["verified_edits"], 0)
        self.assertNotIn("RemoveNode", self.editor.calls)
        self.assertEqual(self.editor.calls.count("DisconnectNodePins"), 1)

    def test_preservation_side_effect_blocks_verification(self):
        self.seed_source_sink()
        desired = {
            "Source": node_spec("Source", count=5, scale=2),
            "Sink": node_spec("Sink", mode="A"),
            "New": node_spec("Source", count=1, scale=1),
        }
        edges = [("Source", "Out", "Sink", "In")]
        plan = self.run_batch(desired, edges)
        self.editor.failure = "side_effect"
        result = self.run_batch(desired, edges, expected_digest=plan["plan_digest"])
        self.assertEqual(result["status"], "needs_readback", result)
        self.assertEqual(result["verified_edits"], 0)
        self.assertIn("Unrelated graph content changed", result["error"])

    def test_mixed_native_and_subgraph_update_with_exact_identity(self):
        self.editor.graph["nodes"].extend([
            node("Native", "Source", {"count": 1, "scale": 1}),
            node("Sub", "Subgraph(Spawn)", {"seed": 2}),
            node("Sink", "Sink", {"mode": "A"}),
        ])
        self.editor.graph["edges"].append(edge("Sub", "Out", "Sink", "In"))
        self.editor.references[self.editor.path("Sub")] = ASSET
        contracts = copy.deepcopy(CONTRACTS)
        desired = {
            "Native": node_spec("Source", count=2, scale=1),
            "Sub": node_spec(SUBGRAPH, seed=3),
            "Sink": node_spec("Sink", mode="A"),
        }
        edges = [("Sub", "Out", "Sink", "In")]
        plan = self.run_batch(desired, edges, contracts=contracts)
        self.assertEqual(plan["status"], "dry_run", plan)
        self.assertEqual(plan["planned_edits"], 2)
        self.assertEqual(plan["update_nodes"], 2)
        result = self.run_batch(desired, edges, contracts=contracts,
                                expected_digest=plan["plan_digest"])
        self.assertEqual(result["status"], "verified", result)
        native = next(n for n in self.editor.graph["nodes"] if n["name"] == "Native")
        self.assertEqual(native["paramOverrides"], {"count": 2, "scale": 1})
        sub = next(n for n in self.editor.graph["nodes"] if n["name"] == "Sub")
        self.assertEqual(sub["paramOverrides"], {"seed": 3})
        self.assertEqual(self.editor.references[self.editor.path("Sub")], ASSET)
        self.assertEqual(self.run_batch(desired, edges, contracts=contracts)["planned_edits"], 0)

    def test_deterministic_planning(self):
        self.seed_source_sink()
        desired = {
            "Source": node_spec("Source", count=4, scale=2),
            "Sink": node_spec("Sink", mode="A"),
            "New": node_spec("Source", count=1, scale=1),
        }
        edges = [("Source", "Out", "Sink", "In"),
                 ("New", "Out", "Sink", "In2")]
        first = self.run_batch(desired, edges, positions={"New": (10, 20)})
        second = self.run_batch(desired, edges, positions={"New": (10, 20)})
        self.assertEqual(first["plan_digest"], second["plan_digest"])
        self.assertEqual(first["changes"], second["changes"])
        self.assertEqual(first["planned_edits"], second["planned_edits"])
        # Direct planner output is deterministic across repeated calls/set order.
        existing = {
            "Source": node_spec("Source", count=5, scale=2),
            "Sink": node_spec("Sink", mode="A"),
        }
        existing_edges = {("Source", "Out", "Sink", "In")}
        plans = [plan_graph(
            desired, edges, existing, existing_edges, CONTRACTS,
            positions={"New": (10, 20)},
            existing_positions={"Source": "(0, 0)", "Sink": "(0, 0)"},
            existing_keys={"Source", "Sink", "Unrelated"}) for _ in range(2)]
        self.assertEqual(plans[0], plans[1])
        self.assertEqual([p["kind"] for p in plans[0].values()],
                         ["update_node", "add_node", "connect"])
        self.assertEqual(list(plans[0]), ["update:Source", "node:New", "edge:1"])

    def test_missing_scope_and_unknown_mode_blocked(self):
        self.seed_source_sink()
        desired = {"Source": node_spec("Source", count=5, scale=2),
                   "Sink": node_spec("Sink", mode="A")}
        edges = [("Source", "Out", "Sink", "In")]
        self.assertEqual(self.run_batch(desired, edges, mode="managed_scope")["status"],
                         "blocked")
        self.assertEqual(self.run_batch(desired, edges, mode="managed_scope",
                                        scope=[])["status"], "blocked")
        self.assertEqual(self.run_batch(desired, edges, mode="bad")["status"], "blocked")
        self.assertNotIn("UpdateNode", self.editor.calls)

    def test_report_changes_show_destructive_and_added_details(self):
        plan = self.run_batch(
            {"New": node_spec(SUBGRAPH, seed=1)},
            [],
            positions={"New": (30, 40)})
        self.assertEqual(plan["status"], "dry_run", plan)
        change = plan["changes"][0]
        self.assertEqual(change["kind"], "add_node")
        self.assertEqual(change["node"], "New")
        self.assertEqual(change["class"], SUBGRAPH)
        self.assertEqual(change["parameters"], {"seed": 1})
        self.assertEqual(change["position"], [30, 40])
        self.assertNotIn("destructive", change)
        self.assertNotIn("nodes", plan)
        self.assertNotIn("edges", plan)


if __name__ == "__main__":
    unittest.main()
