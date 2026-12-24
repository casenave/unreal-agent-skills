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


SUBGRAPH_PREFIX = "Subgraph:"


def _subgraph_path(class_id):
    if class_id.startswith(SUBGRAPH_PREFIX):
        path = class_id[len(SUBGRAPH_PREFIX):]
        if not re.fullmatch(r"/[A-Za-z0-9_]+/(?:[A-Za-z0-9_]+/)*([A-Za-z0-9_]+)\.\1", path):
            raise ValueError("Subgraph requires a full Unreal object path")
        return path
    if class_id.startswith("Subgraph("):
        raise ValueError("Subgraph display names are ambiguous; use Subgraph:/Mount/Path.Asset")
    return None


def read_subgraph_asset(unreal_api, node_path):
    """Read the actual source asset from the reflected node, never its title."""
    node = unreal_api.find_object(None, node_path, unreal_api.PCGNode, False)
    if node is None or node.get_path_name() != node_path:
        raise ValueError("Cannot resolve exact subgraph node")
    settings = node.get_settings()
    if not isinstance(settings, unreal_api.PCGSubgraphSettings):
        raise ValueError("Node is not a native PCG subgraph")
    if settings.get_editor_property("subgraph_override") is not None:
        raise ValueError("Subgraph override requires explicit migration")
    instance = settings.get_editor_property("subgraph_instance")
    base = instance.get_editor_property("graph") if instance is not None else None
    if base is None or not isinstance(base, unreal_api.PCGGraph):
        raise ValueError("Subgraph does not reference a concrete PCGGraph asset")
    return base.get_path_name()


def _subgraph_contract(path, schema):
    if schema["name"] != path.rsplit(".", 1)[-1]:
        raise ValueError("Unexpected subgraph schema identity")
    params = json.loads(schema["graphParamsSchema"])
    if not isinstance(params, dict) or any(not isinstance(v, dict) for v in params.values()):
        raise ValueError("Unsupported subgraph parameter schema")
    def pins(items):
        result = {}
        for pin in items:
            name, kind = pin["name"], pin["type"]
            if not name or not kind or name in result:
                raise ValueError("Ambiguous subgraph pin contract")
            result[name] = kind
        return result
    return {"parameters": sorted(params), "inputs": pins(schema["inputPins"]),
            "outputs": pins(schema["outputPins"]), "parameter_schema": params,
            "source_path": path}


def _validate_parameter(value, schema):
    """Conservative JSON shape check; native Unreal remains the final authority."""
    kind = schema.get("type")
    types = {"boolean": lambda v: type(v) is bool,
             "integer": lambda v: type(v) is int,
             "number": lambda v: type(v) in (int, float),
             "string": lambda v: isinstance(v, str),
             "array": lambda v: isinstance(v, list),
             "object": lambda v: isinstance(v, dict),
             "null": lambda v: v is None}
    if value is None and schema.get("default", False) is None:
        return
    if kind not in types or not types[kind](value):
        raise ValueError("Unsupported or mismatched subgraph parameter type: " + str(kind))
    if "enum" in schema and value not in schema["enum"]:
        raise ValueError("Subgraph parameter not in enum")
    if kind == "array":
        for item in value:
            _validate_parameter(item, schema["items"])
    if kind == "object":
        properties = schema.get("properties", {})
        if not set(schema.get("required", ())) <= set(value) or not set(value) <= set(properties):
            raise ValueError("Unexpected/missing subgraph parameter fields")
        for key, item in value.items():
            _validate_parameter(item, properties[key])


def _node_spec(node, subgraph_reader=None):
    if node["bEnabled"] is not True:
        raise ValueError("Requested existing node is disabled")
    class_id = node["nodeType"]
    if class_id.startswith("Subgraph("):
        if subgraph_reader is None:
            raise ValueError("Exact subgraph asset readback required")
        path = subgraph_reader(node["path"])
        class_id = SUBGRAPH_PREFIX + path
        _subgraph_path(class_id)
    return {"class": class_id, "parameters": node["paramOverrides"]}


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
        path = _subgraph_path(spec["class"])
        if path is not None:
            for name, value in spec["parameters"].items():
                _validate_parameter(value, contracts[spec["class"]]["parameter_schema"][name])
        if key not in existing:
            if key.casefold() in {k.casefold() for k in existing}:
                raise ValueError("Existing node differs in spelling: " + key)
            if spec["class"] in ("Input Node", "Output Node"):
                raise ValueError("Built-in node addition not supported by this adapter")
    if any(len(e) != 4 or not all(isinstance(v, str) and v for v in e) for e in edges):
        raise ValueError("Expected four nonempty edge fields")


async def run_native_graph(call_tool, graph_path, nodes, edges, contracts, *,
                           planner, metrics, owned_graphs, expected_digest=None,
                           check_scope=None, positions=None, max_edits=40, time_budget=45.0,
                           subgraph_reader=None):
    """Dry-run by default; apply only against the reviewed plan_digest.

    contracts: planner format, from current engine/registry (not inferred).
    check_scope: async callback(graph_path) -> True after checking editor
      world, ownership, recovery point and exclusive edit scope; required to apply.
    Subgraphs use class="Subgraph:/Mount/Folder/Asset.Asset"; contracts are
      fetched from GetGraphSchema per unique asset and refreshed around writes.
      subgraph_reader(node_path) must return the actual reflected asset path.
      The scope callback must also ensure dependencies are acyclic and stable.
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
        # Resolve one interface per unique referenced asset; do not trust a stale
        # caller-supplied subgraph contract. Re-fetch after scope check on apply.
        subgraphs = {spec["class"]: _subgraph_path(spec["class"]) for spec in nodes.values()}
        subgraphs = {k: v for k, v in subgraphs.items() if v is not None}
        if graph_path in subgraphs.values():
            raise ValueError("Direct recursive subgraph reference")
        if subgraphs and subgraph_reader is None:
            raise ValueError("Exact subgraph asset readback callback required")
        async def resolve_subgraphs():
            result = {}
            for class_id, path in sorted(subgraphs.items()):
                raw = await invoke("GetGraphSchema", graph={"refPath": path})
                result[class_id] = _subgraph_contract(path, raw)
            return result
        resolved = await resolve_subgraphs()
        contracts.update(resolved)
        report["subgraph_interfaces"] = len(resolved)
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
        existing_specs = {k: _node_spec(existing[k], subgraph_reader) for k in nodes if k in existing}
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
            if await resolve_subgraphs() != resolved:
                raise ValueError("Subgraph interface changed during scope check")
            if any(_node_spec(current_node, subgraph_reader) != existing_specs[k]
                   for k, current_node in _graph_state(graph_path, current)[0].items()
                   if k in existing_specs):
                raise ValueError("Existing subgraph reference changed during scope check")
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
                    args = dict(graph=graph, nodeName=key,
                                jsonParams=_canonical(spec["parameters"]),
                                xPositionIdx=x, yPositionIdx=y)
                    path = subgraphs.get(spec["class"])
                    if path is not None:
                        ref = await invoke("AddSubgraphNode", subGraphForNode={"refPath": path}, **args)
                    else:
                        ref = await invoke("AddNode", nativeNodeType=spec["class"], **args)
                    if ref["refPath"] != graph_path + ":" + key:
                        raise ValueError("Unexpected added node reference")
                    refs[key] = {"refPath": ref["refPath"]}
                    if path is not None and subgraph_reader(ref["refPath"]) != path:
                        raise ValueError("Added subgraph asset reference mismatch")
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
            if any(_canonical(_node_spec(actual[k], subgraph_reader)) != _canonical(v) for k, v in nodes.items()):
                raise ValueError("Node type/parameter readback mismatch")
            if any(actual[k]["position"] != f"({x}, {y})"
                   for k, (x, y) in positions.items()):
                raise ValueError("Explicit node position readback mismatch")
            if await resolve_subgraphs() != resolved:
                raise ValueError("Subgraph interface changed during application")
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
