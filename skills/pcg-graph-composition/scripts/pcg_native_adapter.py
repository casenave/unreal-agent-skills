"""Bounded declarative PCG edits via UE 5.9's native MCP Python call_tool.

Load after pcg_graph_builder.py and execution_metrics.py (or inject their
plan_graph and ExecutionMetrics objects). No Unreal import, save or generation.
Patch mode is the default; managed-scope reconciliation requires an explicit
scope. Node type/subgraph replacement and parameter resets are rejected by the
default planner because verified UpdateNode only patches overrides.
"""
import asyncio
import hashlib
import inspect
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


def _edge(value):
    if (not isinstance(value, (tuple, list)) or len(value) != 4
            or not all(isinstance(v, str) and v for v in value)):
        raise ValueError("Expected four nonempty edge fields")
    return tuple(value)


def _position(value):
    if isinstance(value, str):
        text = value.strip()
        if not (text.startswith("(") and text.endswith(")")):
            raise ValueError("Invalid node position readback: " + value)
        parts = text[1:-1].split(",")
        if len(parts) != 2:
            raise ValueError("Invalid node position readback: " + value)
        try:
            return int(parts[0].strip()), int(parts[1].strip())
        except ValueError:
            raise ValueError("Invalid node position readback: " + value) from None
    if (isinstance(value, (tuple, list)) and len(value) == 2
            and all(type(v) is int for v in value)):
        return value[0], value[1]
    raise ValueError("Invalid node position: " + repr(value))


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
        if spec["class"] not in contracts:
            raise ValueError("Missing verified node contract: " + str(spec["class"]))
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
    for edge in edges:
        src, out, dst, inp = _edge(edge)
        if src not in nodes or dst not in nodes:
            raise ValueError("Desired edge endpoint is not in the manifest")
        a = contracts[nodes[src]["class"]]
        z = contracts[nodes[dst]["class"]]
        if out not in a["outputs"] or inp not in z["inputs"]:
            raise ValueError("Unverified pin")
        if a["outputs"][out] != z["inputs"][inp]:
            raise ValueError("Pin types differ; explicit adapter required")


def _normalize_mode(mode):
    if mode in ("additive", "patch"):
        return "patch"
    if mode in ("managed", "managed_scope"):
        return "managed_scope"
    raise ValueError("Unknown reconciliation mode: " + str(mode))


def _freeze_controls(mode, scope, remove_nodes, remove_edges, reset_parameters):
    mode = _normalize_mode(mode)
    if scope is None:
        scope_list = None
    else:
        if isinstance(scope, (str, bytes)):
            raise ValueError("Managed scope must be an iterable of node names")
        scope_list = list(scope)
        if any(not isinstance(v, str) or not v for v in scope_list):
            raise ValueError("Invalid managed scope node name")
        scope_list.sort()
    if isinstance(remove_nodes, (str, bytes)):
        raise ValueError("remove_nodes must be an iterable of node names")
    remove_nodes_list = []
    for value in remove_nodes:
        if not isinstance(value, str) or not value:
            raise ValueError("Invalid node removal name")
        remove_nodes_list.append(value)
    remove_nodes_list = sorted(set(remove_nodes_list))
    if isinstance(remove_edges, (str, bytes)):
        raise ValueError("remove_edges must be an iterable of edges")
    remove_edges_list = sorted({_edge(value) for value in remove_edges})
    if reset_parameters is not None:
        if not isinstance(reset_parameters, dict):
            raise ValueError("reset_parameters must map node names to parameter names")
        normalized_reset = {}
        for key, names in sorted(reset_parameters.items()):
            if isinstance(names, str) or not isinstance(names, (list, tuple, set, frozenset)):
                raise ValueError("Invalid parameter reset request for: " + str(key))
            normalized_reset[key] = sorted(set(names))
        reset_parameters = normalized_reset
    return mode, scope_list, remove_nodes_list, remove_edges_list, reset_parameters


def _planner_supports_reconciliation(planner):
    try:
        signature = inspect.signature(planner)
    except (TypeError, ValueError):
        return False
    return ("mode" in signature.parameters
            or any(p.kind == inspect.Parameter.VAR_KEYWORD
                   for p in signature.parameters.values()))


def _order_operations(operations):
    remaining = list(operations)
    done = set()
    order = []
    all_ids = set(remaining)
    while remaining:
        ready = [key for key in remaining
                 if set(operations[key].get("depends", ())) <= done]
        if not ready:
            missing = sorted({dep for key in remaining
                              for dep in operations[key].get("depends", ())
                              if dep not in all_ids})
            if missing:
                raise ValueError("Missing operation dependencies: " + ", ".join(missing))
            raise ValueError("Cyclic operation dependencies")
        key = ready[0]
        remaining.remove(key)
        done.add(key)
        order.append(key)
    return order


def _validate_plan(operations, order, existing, existing_specs, nodes, old_edges,
                   desired_edges, contracts, positions, removed_nodes, removed_edges):
    supported = {"add_node", "connect", "update_node", "reposition_node",
                 "remove_node", "remove_edge"}
    available = set(existing)
    for op_id in order:
        op = operations[op_id]
        if not isinstance(op, dict) or op.get("kind") not in supported:
            raise ValueError("Unsupported operation: " + str(op_id))
        kind = op["kind"]
        if kind == "remove_edge":
            edge = _edge(op["edge"])
            if edge not in old_edges:
                raise ValueError("Planned edge removal is not present: " + repr(edge))
            op["edge"] = edge
        elif kind == "remove_node":
            key = op["key"]
            if key not in existing or key in nodes or key not in available:
                raise ValueError("Invalid planned node removal: " + str(key))
            for edge in old_edges:
                if key in (edge[0], edge[2]) and edge not in removed_edges:
                    raise ValueError("Node removal lacks edge disconnection: " + key)
            available.remove(key)
        elif kind == "update_node":
            key = op["key"]
            if key not in existing or key not in nodes or key not in available:
                raise ValueError("Invalid planned node update: " + str(key))
            if key not in existing_specs or existing_specs[key]["class"] != nodes[key]["class"]:
                raise ValueError("Planned node update changes node type: " + key)
            changed = op.get("parameters")
            if not isinstance(changed, dict) or not changed:
                raise ValueError("Empty or invalid planned parameter update: " + key)
            if not set(changed) <= set(nodes[key]["parameters"]):
                raise ValueError("Update parameters not in desired state: " + key)
            contract = contracts.get(nodes[key]["class"])
            if not contract or not set(changed) <= set(contract["parameters"]):
                raise ValueError("Unverified parameters in update: " + key)
        elif kind == "add_node":
            key, spec = op["key"], op.get("spec")
            if key not in nodes or spec != nodes[key] or key in available:
                raise ValueError("Invalid planned node addition: " + str(key))
            available.add(key)
        elif kind == "connect":
            edge = _edge(op["edge"])
            if edge not in desired_edges:
                raise ValueError("Planned connection is not in the desired manifest: " + repr(edge))
            src, out, dst, inp = edge
            if src not in available or dst not in available:
                raise ValueError("Connection endpoint is not available: " + repr(edge))
            if src not in nodes or dst not in nodes:
                raise ValueError("Connection endpoint is not in the manifest")
            contract_a = contracts.get(nodes[src]["class"])
            contract_z = contracts.get(nodes[dst]["class"])
            if (not contract_a or not contract_z
                    or out not in contract_a["outputs"] or inp not in contract_z["inputs"]
                    or contract_a["outputs"][out] != contract_z["inputs"][inp]):
                raise ValueError("Invalid planned connection pins: " + repr(edge))
            op["edge"] = edge
        elif kind == "reposition_node":
            key = op["key"]
            if key not in existing or key not in nodes or key not in available:
                raise ValueError("Invalid planned reposition: " + str(key))
            if key not in positions or tuple(op.get("position", ())) != tuple(positions[key]):
                raise ValueError("Planned position differs from manifest: " + key)
    for key in removed_nodes:
        if key in available:
            raise ValueError("Removed node still available: " + key)


def _change_entries(operations):
    changes = []
    for op_id, op in operations.items():
        kind = op["kind"]
        entry = {"op": op_id, "kind": kind}
        if kind in ("remove_node", "remove_edge"):
            entry["destructive"] = True
        if kind == "add_node":
            entry.update(node=op["key"], **{"class": op["spec"]["class"]},
                         parameters=op["spec"]["parameters"])
            if op.get("position") is not None:
                entry["position"] = list(op["position"])
        elif kind == "update_node":
            entry.update(node=op["key"], parameters=op["parameters"])
        elif kind == "reposition_node":
            entry.update(node=op["key"], position=list(op["position"]))
        elif kind == "remove_node":
            entry["node"] = op["key"]
        else:
            entry["edge"] = list(op["edge"])
        changes.append(entry)
    return changes


async def run_native_graph(call_tool, graph_path, nodes, edges, contracts, *,
                           planner, metrics, owned_graphs, expected_digest=None,
                           check_scope=None, positions=None, max_edits=40,
                           time_budget=45.0, subgraph_reader=None, mode="patch",
                           scope=None, remove_nodes=(), remove_edges=(),
                           reset_parameters=None):
    """Dry-run by default; apply only against the reviewed plan_digest.

    contracts: planner format, from current engine/registry (not inferred).
    check_scope: async callback(graph_path) -> True after checking editor
      world, ownership, recovery point and exclusive edit scope; required to apply.
    Subgraphs use class="Subgraph:/Mount/Folder/Asset.Asset"; contracts are
      fetched from GetGraphSchema per unique asset and refreshed around writes.
      subgraph_reader(node_path) must return the actual reflected asset path.
      The scope callback must also ensure dependencies are acyclic and stable.
    mode="patch" preserves unspecified graph content; mode="managed_scope"
      reconciles scope nodes and edges touching them, without treating content
      outside scope as deletion requests. Explicit remove_nodes/remove_edges
      work in either mode. Parameter resets and type/asset replacement are
      rejected by the default planner because native UpdateNode only patches.
    metrics: a fresh ExecutionMetrics instance. The result includes its marker.
    The caller must not save/generate after any status other than verified.
    """
    start = time.monotonic()
    report = {"status": "blocked", "graph": graph_path, "planned_edits": 0,
              "write_attempts": 0, "verified_edits": 0, "save_performed": False}
    stage = "preflight"
    attempted = []
    completed = []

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
        mode, scope_list, remove_nodes_list, remove_edges_list, reset_parameters = (
            _freeze_controls(mode, scope, remove_nodes, remove_edges, reset_parameters))
        # Freeze the manifest before waiting on editor calls.
        nodes = json.loads(_canonical(nodes))
        edges = [tuple(_edge(e)) for e in edges]
        contracts = json.loads(_canonical(contracts))
        positions = {key: _position(value) for key, value in dict(positions or {}).items()}
        if any(key not in nodes for key in positions):
            raise ValueError("Invalid explicit node positions")
        report["mode"] = mode
        if mode == "managed_scope":
            report["managed_scope"] = scope_list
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
        existing_positions = {key: value.get("position") for key, value in existing.items()}
        plan_digest = hashlib.sha256(_canonical({
            "baseline": digest, "nodes": nodes, "edges": edges,
            "contracts": contracts, "positions": positions, "mode": mode,
            "scope": scope_list, "remove_nodes": remove_nodes_list,
            "remove_edges": [list(e) for e in remove_edges_list],
            "reset_parameters": reset_parameters,
        }).encode("utf-8")).hexdigest()
        report["plan_digest"] = plan_digest
        existing_specs = {}
        for key in nodes:
            if key in existing:
                existing_specs[key] = _node_spec(existing[key], subgraph_reader)
        supports_reconciliation = _planner_supports_reconciliation(planner)
        if supports_reconciliation:
            operations = planner(
                nodes, edges, existing_specs, old_edges, contracts,
                positions=positions, existing_positions=existing_positions,
                existing_keys=set(existing), mode=mode, scope=scope_list,
                remove_nodes=remove_nodes_list, remove_edges=remove_edges_list,
                reset_parameters=reset_parameters)
        else:
            if (mode != "patch" or scope_list or remove_nodes_list
                    or remove_edges_list or reset_parameters):
                raise ValueError("Planner does not support declarative reconciliation")
            if any(key in existing and existing[key]["position"] != f"({x}, {y})"
                   for key, (x, y) in positions.items()):
                raise ValueError("Existing position differs; explicit migration required")
            operations = planner(nodes, edges, existing_specs, old_edges, contracts)
        if not isinstance(operations, dict):
            raise ValueError("Planner must return an operation mapping")
        order = _order_operations(operations)
        removed_nodes = {op["key"] for op in operations.values() if op["kind"] == "remove_node"}
        removed_edges = {op["edge"] for op in operations.values() if op["kind"] == "remove_edge"}
        _validate_plan(operations, order, existing, existing_specs, nodes, old_edges,
                       set(edges), contracts, positions, removed_nodes, removed_edges)
        expected_names = (set(existing) - removed_nodes) | set(nodes)
        expected_edges = (old_edges - removed_edges) | set(edges)
        if any(e[0] in removed_nodes or e[2] in removed_nodes for e in expected_edges):
            raise ValueError("Plan retains edges incident to removed nodes")
        report["planned_edits"] = len(operations)
        report["add_nodes"] = sum(o["kind"] == "add_node" for o in operations.values())
        report["connect_edges"] = sum(o["kind"] == "connect" for o in operations.values())
        report["update_nodes"] = sum(o["kind"] == "update_node" for o in operations.values())
        report["remove_nodes"] = sum(o["kind"] == "remove_node" for o in operations.values())
        report["remove_edges"] = sum(o["kind"] == "remove_edge" for o in operations.values())
        report["reposition_nodes"] = sum(o["kind"] == "reposition_node" for o in operations.values())
        report["destructive_edits"] = report["remove_nodes"] + report["remove_edges"]
        report["changes"] = _change_entries(operations)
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
            current_nodes, current_edges, current_digest = _graph_state(graph_path, current)
            if current_digest != digest:
                raise ValueError("Graph changed during scope check")
            if await resolve_subgraphs() != resolved:
                raise ValueError("Subgraph interface changed during scope check")
            if any(_node_spec(current_node, subgraph_reader) != existing_specs[k]
                   for k, current_node in current_nodes.items()
                   if k in existing_specs):
                raise ValueError("Existing subgraph reference changed during scope check")
            stage = "apply"
            refs = {k: {"refPath": n["path"]} for k, n in existing.items()}
            for op_id in order:
                if time.monotonic() - start >= time_budget:
                    raise TimeoutError("Batch time budget reached between writes")
                op = operations[op_id]
                attempted.append(op_id)
                report["write_attempts"] += 1
                kind = op["kind"]
                if kind == "remove_edge":
                    src, out, dst, inp = op["edge"]
                    ok = await invoke("DisconnectNodePins", fromNode=refs[src],
                                      fromPinLabel=out, toNode=refs[dst], toPinLabel=inp)
                    if ok is not True:
                        raise ValueError("DisconnectNodePins failed for edge: " + repr(op["edge"]))
                elif kind == "remove_node":
                    key = op["key"]
                    ok = await invoke("RemoveNode", graph=graph, node=refs[key])
                    if ok is not True:
                        raise ValueError("RemoveNode failed for: " + key)
                    refs.pop(key, None)
                elif kind == "update_node":
                    key, changed = op["key"], op["parameters"]
                    ok = await invoke("UpdateNode", node=refs[key],
                                      jsonParams=_canonical(changed))
                    if ok is not True:
                        raise ValueError("UpdateNode failed for: " + key)
                elif kind == "add_node":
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
                    if not isinstance(ref, dict) or ref.get("refPath") != graph_path + ":" + key:
                        raise ValueError("Unexpected added node reference")
                    refs[key] = {"refPath": ref["refPath"]}
                    if path is not None and subgraph_reader(ref["refPath"]) != path:
                        raise ValueError("Added subgraph asset reference mismatch")
                elif kind == "connect":
                    src, out, dst, inp = op["edge"]
                    extra = await invoke("ConnectNodePins", fromNode=refs[src],
                                         fromPinLabel=out, toNode=refs[dst], toPinLabel=inp)
                    if extra != []:
                        raise ValueError("Unexpected implicit conversion/filter nodes")
                elif kind == "reposition_node":
                    key, (x, y) = op["key"], op["position"]
                    ok = await invoke("RepositionNode", node=refs[key],
                                      xPositionIdx=x, yPositionIdx=y)
                    if ok is not True:
                        raise ValueError("RepositionNode failed for: " + key)
                else:
                    raise ValueError("Unsupported operation")
                completed.append(op_id)
            stage = "readback"
            after = await invoke("GetGraphStructure", graph=graph)
            actual, actual_edges, final_digest = _graph_state(graph_path, after)
            if set(actual) != expected_names or actual_edges != expected_edges:
                raise ValueError("Final topology differs from desired reconciliation")
            if before["description"] != after["description"]:
                raise ValueError("Graph description changed unexpectedly")
            for key, original in existing.items():
                if key in removed_nodes:
                    continue
                if key not in nodes:
                    if _canonical(actual[key]) != _canonical(original):
                        raise ValueError("Unrelated graph content changed: " + key)
                    continue
                for field in ("name", "path", "title", "comment", "bEnabled", "nodeType"):
                    if actual[key].get(field) != original.get(field):
                        raise ValueError("Existing node metadata changed: " + key)
                expected_position = positions.get(key)
                expected_text = (original["position"] if expected_position is None
                                 else f"({expected_position[0]}, {expected_position[1]})")
                if actual[key]["position"] != expected_text:
                    raise ValueError("Node position readback mismatch: " + key)
                if _canonical(_node_spec(actual[key], subgraph_reader)) != _canonical(nodes[key]):
                    raise ValueError("Node type/parameter readback mismatch: " + key)
            for key in set(nodes) - set(existing):
                x, y = positions.get(key, (0, 0))
                if actual[key]["path"] != graph_path + ":" + key:
                    raise ValueError("Added node identity readback mismatch: " + key)
                if actual[key]["position"] != f"({x}, {y})":
                    raise ValueError("Added node position readback mismatch: " + key)
                if _canonical(_node_spec(actual[key], subgraph_reader)) != _canonical(nodes[key]):
                    raise ValueError("Node type/parameter readback mismatch: " + key)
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
        report["completed_operations"] = completed[-10:]
        report["completed_operation_count"] = len(completed)
    report["elapsed_seconds"] = round(time.monotonic() - start, 3)
    # Print is editor log only; put the marker in the actual final tool result.
    metrics.emit(lambda marker: report.update(audit_marker=marker))
    return report
