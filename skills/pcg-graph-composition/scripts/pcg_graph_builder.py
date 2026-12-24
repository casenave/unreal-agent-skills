"""Plan additive PCG graph changes using verified contracts and stable identities.

The caller supplies actual native bindings and graph readback. No guessed Unreal APIs.
"""
def plan_graph(nodes, edges, existing_nodes, existing_edges, contracts):
    operations = {}
    for key, spec in nodes.items():
        contract = contracts[spec["class"]]
        if key in existing_nodes:
            if existing_nodes[key] != spec:
                raise ValueError("Existing node differs; explicit migration required: " + key)
            continue
        if not set(spec.get("parameters", {})) <= set(contract["parameters"]):
            raise ValueError("Unverified parameters: " + key)
        operations["node:" + key] = {"kind": "add_node", "key": key, "spec": spec,
                                     "metric": "graph_edits"}
    for i, edge in enumerate(edges):
        src, out, dst, inp = edge
        a, z = contracts[nodes[src]["class"]], contracts[nodes[dst]["class"]]
        if out not in a["outputs"] or inp not in z["inputs"]:
            raise ValueError("Unverified pin")
        if a["outputs"][out] != z["inputs"][inp]:
            raise ValueError("Pin types differ; explicit adapter required")
        if tuple(edge) in existing_edges:
            continue
        operations["edge:" + str(i)] = {"kind": "connect", "edge": edge,
            "depends": [k for k in ("node:" + src, "node:" + dst) if k in operations],
            "metric": "graph_edits"}
    return operations
