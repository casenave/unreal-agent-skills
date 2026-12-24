"""Plan declarative PCG graph reconciliation using verified contracts.

The caller supplies actual native bindings and graph readback. No guessed Unreal
APIs. The additive/patch mode remains the default. Managed-scope mode reconciles
only an explicitly identified node subset; omitted content outside it is never
treated as a deletion request. Operations are deterministic and dependency
ordered, and an already matching graph plans zero operations.
"""
import json


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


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


def _edge(value):
    if (not isinstance(value, (tuple, list)) or len(value) != 4
            or not all(isinstance(v, str) and v for v in value)):
        raise ValueError("Expected four nonempty edge fields")
    return tuple(value)


def _contract(contracts, class_id):
    try:
        contract = contracts[class_id]
        contract["parameters"], contract["inputs"], contract["outputs"]
    except (KeyError, TypeError):
        raise ValueError("Missing verified node contract: " + str(class_id)) from None
    return contract


def order_operations(operations):
    """Return deterministic dependency order, rejecting missing/cyclic edges."""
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


def plan_graph(nodes, edges, existing_nodes, existing_edges, contracts, *,
               positions=None, existing_positions=None, existing_keys=None,
               mode="patch", scope=None, remove_nodes=(), remove_edges=(),
               reset_parameters=None):
    """Compute minimal ordered operations reconciling desired and current state.

    mode="patch" (alias "additive") only adds/updates/removes explicitly listed
    content and preserves unspecified nodes and edges. mode="managed_scope"
    also removes existing nodes listed in scope that are absent from nodes, and
    existing edges touching scope that are absent from edges. Explicit
    remove_nodes/remove_edges work in both modes. Node type/subgraph replacement
    and parameter resets are rejected because verified native UpdateNode only
    patches overrides and cannot reliably perform those changes.
    """
    if mode in ("additive", "patch"):
        mode = "patch"
    elif mode in ("managed", "managed_scope"):
        mode = "managed_scope"
    else:
        raise ValueError("Unknown reconciliation mode: " + str(mode))
    if not isinstance(nodes, dict):
        raise ValueError("Nodes must be a mapping")
    if reset_parameters is not None:
        if not isinstance(reset_parameters, dict):
            raise ValueError("reset_parameters must map node names to parameter names")
        for key, names in reset_parameters.items():
            if isinstance(names, str) or not isinstance(names, (list, tuple, set, frozenset)):
                raise ValueError("Invalid parameter reset request for: " + str(key))
            if list(names):
                raise ValueError(
                    "Parameter reset is not supported by verified native UpdateNode "
                    "(patch-only); explicit migration required for: " + str(key))
    positions = {} if positions is None else dict(positions)
    for key, value in positions.items():
        if key not in nodes:
            raise ValueError("Position references a node outside the manifest: " + str(key))
        positions[key] = _position(value)
    existing_positions = {} if existing_positions is None else {
        key: _position(value) for key, value in existing_positions.items()}
    existing_edges = {_edge(edge) for edge in existing_edges}
    desired_edges = [_edge(edge) for edge in edges]
    if len(set(desired_edges)) != len(desired_edges):
        raise ValueError("Duplicate desired edges")
    if existing_keys is None:
        existing_keys = set(existing_nodes)
    else:
        existing_keys = set(existing_keys) | set(existing_nodes)
    existing_casefold = {}
    for key in existing_keys:
        folded = str(key).casefold()
        if folded in existing_casefold and existing_casefold[folded] != key:
            raise ValueError("Ambiguous existing node identity: " + str(key))
        existing_casefold[folded] = key
    folded_desired = {}
    for key in nodes:
        if not isinstance(key, str) or not key:
            raise ValueError("Invalid stable node name")
        folded = key.casefold()
        if folded in folded_desired:
            raise ValueError("Case-insensitive duplicate node names")
        folded_desired[folded] = key

    explicit_remove_nodes = set()
    for key in remove_nodes:
        if not isinstance(key, str) or not key:
            raise ValueError("Invalid node removal name")
        if key not in existing_keys and key.casefold() in existing_casefold:
            raise ValueError("Removed node differs from existing spelling: " + key)
        explicit_remove_nodes.add(key)
    conflict = explicit_remove_nodes & set(nodes)
    if conflict:
        raise ValueError("Cannot both keep and remove node: " + sorted(conflict)[0])

    scope_set = None
    if mode == "managed_scope":
        if scope is None or isinstance(scope, (str, bytes)):
            raise ValueError("Managed-scope mode requires an explicit scope of node names")
        try:
            scope_values = list(scope)
        except TypeError:
            raise ValueError("Managed scope must be an iterable of node names") from None
        if not scope_values:
            raise ValueError("Managed scope must identify at least one node")
        scope_set = set()
        folded_scope = set()
        for key in scope_values:
            if not isinstance(key, str) or not key:
                raise ValueError("Invalid managed scope node name")
            if key.casefold() in folded_scope:
                raise ValueError("Case-insensitive duplicate managed scope name: " + key)
            folded_scope.add(key.casefold())
            if key not in nodes and key not in existing_keys and key.casefold() in existing_casefold:
                raise ValueError("Managed scope node differs from existing spelling: " + key)
            scope_set.add(key)

    # Validate desired node specs and contracts.
    for key, spec in nodes.items():
        if not isinstance(spec, dict) or set(spec) != {"class", "parameters"}:
            raise ValueError("Expected class and explicit parameter dictionary")
        if not isinstance(spec["class"], str) or not spec["class"]:
            raise ValueError("Invalid node class: " + key)
        if not isinstance(spec["parameters"], dict):
            raise ValueError("Expected explicit parameter dictionary: " + key)
        _canonical(spec)
        contract = _contract(contracts, spec["class"])
        if not set(spec["parameters"]) <= set(contract["parameters"]):
            raise ValueError("Unverified parameters: " + key)
        if key in existing_keys and key not in existing_nodes:
            raise ValueError("Existing node spec required for reconciliation: " + key)
        if key not in existing_keys and key.casefold() in existing_casefold:
            raise ValueError("Existing node differs in spelling: " + key)
        if key in existing_nodes:
            old = existing_nodes[key]
            if not isinstance(old, dict) or "class" not in old or "parameters" not in old:
                raise ValueError("Invalid existing node spec: " + key)
            if old["class"] != spec["class"]:
                raise ValueError(
                    "Node type/subgraph asset replacement requires explicit remove+add "
                    "migration and is not supported: " + key)
            if not isinstance(old["parameters"], dict):
                raise ValueError("Invalid existing node parameters: " + key)
            reset = sorted(set(old["parameters"]) - set(spec["parameters"]))
            if reset:
                raise ValueError(
                    "Parameter reset is not supported by verified native UpdateNode "
                    "(patch-only); existing overrides would be removed for " + key + ": "
                    + ", ".join(reset))

    allowed_edges = set(desired_edges)
    explicit_remove_edges = set()
    for value in remove_edges:
        edge = _edge(value)
        if edge in allowed_edges:
            raise ValueError("Edge cannot be both desired and removed: " + repr(edge))
        explicit_remove_edges.add(edge)

    removed_node_keys = set(explicit_remove_nodes)
    if scope_set is not None:
        for key in scope_set:
            if key not in nodes and key in existing_keys:
                removed_node_keys.add(key)
    for key in sorted(removed_node_keys):
        if key in nodes:
            raise ValueError("Cannot both keep and remove node: " + key)

    # Validate desired edge endpoints, pins and type compatibility before writes.
    for edge in desired_edges:
        src, out, dst, inp = edge
        if src not in nodes or dst not in nodes:
            raise ValueError("Desired edge endpoint is not in the manifest")
        a = _contract(contracts, nodes[src]["class"])
        z = _contract(contracts, nodes[dst]["class"])
        if out not in a["outputs"] or inp not in z["inputs"]:
            raise ValueError("Unverified pin")
        if a["outputs"][out] != z["inputs"][inp]:
            raise ValueError("Pin types differ; explicit adapter required")

    # Compute explicit and managed-scope removals; never infer deletions for
    # edges or nodes wholly outside the managed scope.
    edges_to_remove = set(explicit_remove_edges)
    if scope_set is not None:
        for edge in existing_edges:
            if edge not in allowed_edges and (edge[0] in scope_set or edge[2] in scope_set):
                edges_to_remove.add(edge)
    for edge in existing_edges:
        if edge[0] in removed_node_keys or edge[2] in removed_node_keys:
            edges_to_remove.add(edge)
    edges_to_remove &= existing_edges

    updates = {}
    for key in sorted(nodes):
        if key not in existing_nodes:
            continue
        old = existing_nodes[key]["parameters"]
        new = nodes[key]["parameters"]
        if _canonical(old) == _canonical(new):
            continue
        updates[key] = {name: new[name] for name in sorted(new)
                        if name not in old
                        or _canonical(old[name]) != _canonical(new[name])}

    additions = sorted(key for key in nodes if key not in existing_nodes)
    connects = [(i, edge) for i, edge in enumerate(desired_edges)
                if edge not in existing_edges]
    for _, edge in connects:
        if edge[0] in updates or edge[2] in updates:
            raise ValueError(
                "Parameter updates may change the pin interface of "
                + (edge[0] if edge[0] in updates else edge[2])
                + "; split updates and new connections into separate reviewed batches")

    repositions = {}
    for key in sorted(positions):
        if key not in existing_nodes:
            continue
        if key not in existing_positions:
            raise ValueError("Existing position required to reconcile: " + key)
        if existing_positions[key] != positions[key]:
            repositions[key] = positions[key]

    # Build operations in safe dependency order.
    operations = {}
    removed_edges_by_node = {}
    for index, edge in enumerate(sorted(edges_to_remove)):
        op_id = "disconnect:" + str(index)
        operations[op_id] = {"kind": "remove_edge", "edge": edge,
                             "depends": [], "metric": "graph_edits"}
        for node_key in (edge[0], edge[2]):
            removed_edges_by_node.setdefault(node_key, []).append(op_id)
    for key in sorted(removed_node_keys):
        operations["remove_node:" + key] = {
            "kind": "remove_node", "key": key,
            "depends": list(removed_edges_by_node.get(key, ())),
            "metric": "graph_edits"}
    for key in sorted(updates):
        operations["update:" + key] = {
            "kind": "update_node", "key": key, "parameters": updates[key],
            "depends": list(removed_edges_by_node.get(key, ())),
            "metric": "graph_edits"}
    for key in additions:
        operations["node:" + key] = {
            "kind": "add_node", "key": key, "spec": nodes[key],
            "position": positions.get(key),
            "depends": [], "metric": "graph_edits"}
    for index, edge in connects:
        op_id = "edge:" + str(index)
        depends = []
        for endpoint in (edge[0], edge[2]):
            add_id = "node:" + endpoint if endpoint in additions else None
            update_id = "update:" + endpoint if endpoint in updates else None
            if add_id:
                depends.append(add_id)
            if update_id:
                depends.append(update_id)
            for remove_id in removed_edges_by_node.get(endpoint, ()):
                if remove_id not in depends:
                    depends.append(remove_id)
        operations[op_id] = {"kind": "connect", "edge": edge,
                             "depends": depends, "metric": "graph_edits"}
    for key in sorted(repositions):
        x, y = repositions[key]
        depends = ["update:" + key] if key in updates else []
        operations["reposition:" + key] = {
            "kind": "reposition_node", "key": key, "position": (x, y),
            "depends": depends, "metric": "graph_edits"}
    order_operations(operations)
    return operations
