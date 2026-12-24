"""Bounded additive PCG edits via UE 5.9's native MCP Python call_tool.

Load after pcg_graph_builder.py and execution_metrics.py (or inject their
plan_graph and ExecutionMetrics objects). No Unreal import, save or generation.
"""
import asyncio
import hashlib
import json
import re
import time

PCG_TOOLSET = "PCGToolset.PCGToolset"


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _graph_state(graph_path, raw):
    if raw["name"] != graph_path.rsplit(".", 1)[-1]:
        raise ValueError("Unexpected graph identity")
    nodes = {}
    paths = set()
    for node in raw["nodes"]:
        name, path = node["name"], node["path"]
        if (not name or name.casefold() in nodes or path in paths
                or not path.startswith(graph_path + ":")):
            raise ValueError("Ambiguous or out-of-graph node identity")
        nodes[name.casefold()] = dict(node)
        paths.add(path)
    edges = [tuple(e[k] for k in ("srcNode", "srcPin", "destNode", "destPin"))
             for e in raw["edges"]]
    if len(set(edges)) != len(edges):
        raise ValueError("Duplicate edges in graph readback")
    by_name = {n["name"]: n for n in nodes.values()}
    if any(e[0] not in by_name or e[2] not in by_name for e in edges):
        raise ValueError("Unresolved edge endpoint")
    digest = hashlib.sha256(_canonical({
        "graph": graph_path, "description": raw["description"],
        "nodes": by_name, "edges": sorted(edges),
    }).encode("utf-8")).hexdigest()
    return by_name, set(edges), digest


def _node_spec(node):
    if node["bEnabled"] is not True:
        raise ValueError("Requested existing node is disabled")
    return {"class": node["nodeType"], "parameters": node["paramOverrides"]}


def _verify_manifest(nodes, edges, existing, contracts):
    if len({k.casefold() for k in nodes}) != len(nodes):
        raise ValueError("Case-insensitive duplicate node names")
    if len(set(edges)) != len(edges):
        raise ValueError("Duplicate desired edges")
    for key, spec in nodes.items():
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            raise ValueError("Invalid stable node name: " + key)
        if set(spec) != {"class", "parameters"} or not isinstance(spec["parameters"], dict):
            raise ValueError("Expected class and explicit parameter dictionary")
        if not set(spec["parameters"]) <= set(contracts[spec["class"]]["parameters"]):
            raise ValueError("Unverified parameters: " + key)
        _canonical(spec)
        if key not in existing:
            if key.casefold() in {k.casefold() for k in existing}:
                raise ValueError("Existing node differs in spelling: " + key)
            if spec["class"] in ("Input Node", "Output Node") or spec["class"].startswith("Subgraph("):
                raise ValueError("Built-in or subgraph addition not supported by this adapter")
    if any(len(e) != 4 or not all(isinstance(v, str) and v for v in e) for e in edges):
        raise ValueError("Expected four nonempty edge fields")


async def run_native_graph(call_tool, graph_path, nodes, edges, contracts, *,
                           planner, metrics, owned_graphs, expected_digest=None,
                           check_scope=None, positions=None, max_edits=40, time_budget=45.0):
    """Dry-run by default; apply only against the reviewed plan_digest.

    contracts: planner format, from current engine/registry (not inferred).
    check_scope: async callback(graph_path) -> True after checking editor
      world, ownership, recovery point and exclusive edit scope; required to apply.
    metrics: a fresh ExecutionMetrics instance. The result includes its marker.
    The caller must not save/generate after any status other than verified.
    """
    start = time.monotonic()
    report = {"status": "blocked", "graph": graph_path, "planned_edits": 0,
              "write_attempts": 0, "verified_edits": 0, "save_performed": False}
    stage = "preflight"
    attempted = []

    async def invoke(name, **args):
        if time.monotonic() - start >= time_budget:
            raise TimeoutError("Batch time budget reached between calls")
        await asyncio.sleep(0)
        raw = await call_tool(PCG_TOOLSET + "." + name, **args)
        # Editor Python call_tool unwraps the MCP returnValue envelope.
        result = raw
        metrics.completed("native_calls")
        return result

    try:
        if (graph_path not in owned_graphs or not isinstance(graph_path, str)
                or not re.fullmatch(r"/Game/(?:[A-Za-z0-9_]+/)*([A-Za-z0-9_]+)\.\1", graph_path)):
            raise ValueError("Target must be an explicitly owned /Game object path")
        if type(max_edits) is not int or not 1 <= max_edits <= 100:
            raise ValueError("max_edits must be between 1 and 100")
        if not 0 < time_budget <= 55:
            raise ValueError("time_budget must be between 0 and 55 seconds")
        # Freeze the manifest before waiting on editor calls.
        nodes = json.loads(_canonical(nodes))
        edges = [tuple(e) for e in edges]
        contracts = json.loads(_canonical(contracts))
        positions = dict(positions or {})
        if any(k not in nodes or len(v) != 2 or any(type(x) is not int for x in v)
               for k, v in positions.items()):
            raise ValueError("Invalid explicit node positions")
        graph = {"refPath": graph_path}
        before = await invoke("GetGraphStructure", graph=graph)
        existing, old_edges, digest = _graph_state(graph_path, before)
        report["baseline_digest"] = digest
        _verify_manifest(nodes, edges, existing, contracts)
        if any(k in existing and existing[k]["position"] != f"({x}, {y})"
               for k, (x, y) in positions.items()):
            raise ValueError("Existing position differs; explicit migration required")
        plan_digest = hashlib.sha256(_canonical({
            "baseline": digest, "nodes": nodes, "edges": edges,
            "contracts": contracts, "positions": positions,
        }).encode("utf-8")).hexdigest()
        report["plan_digest"] = plan_digest
        existing_specs = {k: _node_spec(existing[k]) for k in nodes if k in existing}
        operations = planner(nodes, edges, existing_specs, old_edges, contracts)
        report["planned_edits"] = len(operations)
        report["add_nodes"] = sum(o["kind"] == "add_node" for o in operations.values())
        report["connect_edges"] = sum(o["kind"] == "connect" for o in operations.values())
        if len(operations) > max_edits:
            raise ValueError("Split manifest into smaller coherent batches")
        if expected_digest is None:
            report["status"] = "dry_run"
        else:
            if expected_digest != plan_digest:
                raise ValueError("Stale baseline or changed manifest; inspect and dry-run again")
            if check_scope is None or await check_scope(graph_path) is not True:
                raise ValueError("Editor scope/recovery precondition not confirmed")
            # Scope checks may await; recheck the full observed graph before edits.
            stage = "recheck"
            current = await invoke("GetGraphStructure", graph=graph)
            if _graph_state(graph_path, current)[2] != digest:
                raise ValueError("Graph changed during scope check")
            stage = "apply"
            refs = {k: {"refPath": n["path"]} for k, n in existing.items()}
            for op_id, op in operations.items():
                if time.monotonic() - start >= time_budget:
                    raise TimeoutError("Batch time budget reached between writes")
                attempted.append(op_id)
                report["write_attempts"] += 1
                if op["kind"] == "add_node":
                    key, spec = op["key"], op["spec"]
                    x, y = positions.get(key, (0, 0))
                    ref = await invoke("AddNode", graph=graph,
                                       nativeNodeType=spec["class"], nodeName=key,
                                       jsonParams=_canonical(spec["parameters"]),
                                       xPositionIdx=x, yPositionIdx=y)
                    if ref["refPath"] != graph_path + ":" + key:
                        raise ValueError("Unexpected added node reference")
                    refs[key] = {"refPath": ref["refPath"]}
                elif op["kind"] == "connect":
                    src, out, dst, inp = op["edge"]
                    extra = await invoke("ConnectNodePins", fromNode=refs[src],
                                         fromPinLabel=out, toNode=refs[dst], toPinLabel=inp)
                    if extra != []:
                        raise ValueError("Unexpected implicit conversion/filter nodes")
                else:
                    raise ValueError("Unsupported operation")
            stage = "readback"
            after = await invoke("GetGraphStructure", graph=graph)
            actual, actual_edges, final_digest = _graph_state(graph_path, after)
            expected_names = set(existing) | set(nodes)
            if set(actual) != expected_names or actual_edges != old_edges | set(edges):
                raise ValueError("Final topology differs from additive manifest")
            if before["description"] != after["description"] or any(
                    _canonical(actual[k]) != _canonical(v) for k, v in existing.items()):
                raise ValueError("Pre-existing graph state changed")
            if any(_canonical(_node_spec(actual[k])) != _canonical(v) for k, v in nodes.items()):
                raise ValueError("Node type/parameter readback mismatch")
            if any(actual[k]["position"] != f"({x}, {y})"
                   for k, (x, y) in positions.items()):
                raise ValueError("Explicit node position readback mismatch")
            metrics.completed("graph_edits", len(operations))
            report["verified_edits"] = len(operations)
            report["final_digest"] = final_digest
            report["status"] = "verified"
    except Exception as exc:
        report["status"] = "needs_readback" if attempted else "blocked"
        report["failed_stage"] = stage
        report["error"] = (type(exc).__name__ + ": " + str(exc))[:500]
        report["attempted_operations"] = attempted[-10:]
    report["elapsed_seconds"] = round(time.monotonic() - start, 3)
    # Print is editor log only; put the marker in the actual final tool result.
    metrics.emit(lambda marker: report.update(audit_marker=marker))
    return report
