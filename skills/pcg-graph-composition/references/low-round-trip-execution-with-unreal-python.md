## Low-round-trip execution with Unreal Python

For large, already-understood PCG operations, prefer one bounded editor Python script over one external MCP round trip per node, asset, component or actor. This is especially valuable in interactive/Instant sessions. Keep native PCG as the generation engine; Python orchestrates it, rather than baking sampled vegetation positions.

- Discover actual tool schemas and Python symbols once, then reuse the verified contracts. Use the Python scripting tool's preimported `unreal` and top-level `await call_tool("Toolset.Tool", **arguments)`. Return a compact final dictionary (counts, paths, errors, readbacks), not entire graphs or image payloads.
- Group related reads, duplicate/load assets, property overrides, graph edits and execution into dependency-ordered batches. Assert the current world and ownership before writes. Duplicate shared assets before modifying them; save the duplicate map before loading it. Make retries idempotent (load existing owned assets rather than duplicate again). A failed script can leave earlier writes applied; inspect state before retrying.
- For native graph composition, the same orchestration pattern can batch AddSubgraphNode, AddNativeNode, ConnectNodePins and parameter changes using discovered schemas. Inspect schemas before constructing the batch, keep dependent edits sequential, and validate final edges. Do not infer that every graph operation is safe to parallelize. The batching pattern is reusable; the exact optimal batch size is not established.
- Keep scripts bounded (target under 60 seconds); split expensive generation, cooking and capture from editing when necessary. Do not busy-wait or use blocking sleep in the editor. Stop on reported graph errors unless authorized to diagnose. Execution without reported errors is not proof of generated geometry.
- Prefer one aggregated post-generation verification of mesh/instance counts, spatial constraints, collision, elevation and dirty assets. Save only owned changes after checks; report any unvalidated properties.

### Measured UE 5.9 example: extending a village biome to hills

A 100 m village was preserved in an independent map. One Python write call constructed a 200 m surrounding Dynamic Mesh terrain (6,561 vertices, 9,600 triangles, smooth analytic normals, UVs, maximum elevation about 8 m) using GeometryScriptSimpleMeshBuffers and append_buffers_to_mesh, assigned material and complex-as-simple collision, positioned the viewport and saved the map. Two preceding read calls discovered API details (one failed); total three external calls for terrain creation. The terrain itself was scripted geometry, not a PCG graph.

One subsequent external Python call duplicated the biome sampling graph instance, generator and plant asset into owned assets, set PointsPerSquareMeter to 0.15, rewired generator references, edited filter options, saved the assets, assigned the biome asset to the volume, expanded local/core box extents to 9,900/12,000 cm (correcting core component scale), cleaned both PCG components, and invoked ExecuteGraphInstance for local then core. Both executions returned empty message arrays; actual instance counts, height filter readback, slope contact and final map persistence were not yet verified. Do not claim successful placement from these return values alone. For Unreal struct arrays, reassign edited entries by index and read back nested values after setting the property.

This establishes that broad dependency-ordered editor orchestration can fit in very few external MCP calls, not that internal tool work disappears or that every PCG graph supports identical batching.


### Declarative native PCG batch adapter (UE 5.9)

For additive native-node work use [pcg_native_adapter.py](../scripts/pcg_native_adapter.py), [pcg_graph_builder.py](../scripts/pcg_graph_builder.py) and [execution_metrics.py](../../unreal-mcp-workflow/scripts/execution_metrics.py). These are dependency-free Python helpers: concatenate the reviewed sources in that order (metrics and planner must be defined before invocation), or import them from a verified editor-host checkout. Use the editor's internal async call_tool. Unlike the external MCP envelope, this Python call_tool directly returns the declared return value; this was verified using a read-only GetGraphStructure call in UE 5.9.

1. Establish an authorized, independently owned graph object path and recovery point; verify editor world, exclusive edit scope and current plugin registry. Discover exact native node contracts once, including pin types and parameter JSON. Normalize to the planner's JSON-compatible contract format: each class has parameters (list of verified names), inputs and outputs (pin name to exact type). Never infer types from names. Treat asset references and nested parameter values as separately verified inputs.
2. Describe the desired native nodes as a mapping from stable node names to {"class": native_type, "parameters": overrides}; describe edges as four-item arrays [source, output pin, destination, input pin]. Include any existing endpoints in the manifest using their observed class and overrides. Explicit optional positions map node names to integer (x, y) pairs; provide them for readable new layouts.
3. Run the helper initially without expected_digest: it reads the graph, checks the manifest, and returns a compact dry_run report and plan_digest covering the observed graph, manifest and contracts. Review before applying. Example invocation (scope and contract preparation omitted intentionally):

```python
report = await run_native_graph(
    call_tool, graph_path, nodes, edges, contracts,
    planner=plan_graph, metrics=ExecutionMetrics(),
    owned_graphs=authorized_graph_paths, positions=positions,
)
report
```

4. In a separate bounded Python invocation, reuse the exact same manifest and pass expected_digest=reviewed_plan_digest plus an async check_scope callback that actually verifies the editor world, graph ownership, recovery point and exclusive mutation scope. Never substitute an unconditional True callback. The helper re-reads the graph after checking scope, adds nodes with their verified JSON parameters, connects using actual returned soft references, then checks final nodes, parameter overrides and edges while preserving pre-existing graph state. Existing nodes and edges are skipped; differing nodes require explicit migration. Default cap 40 edits/45 s (hard caps 100/55 s) is a policy, not an engine guarantee; a single native call can exceed the budget.
5. The final result contains the UE_AUDIT_V1 marker in the actual textual result rather than relying on editor print logs. Only status verified permits proceeding to independent generation/output checks; it does not authorize saving. If status needs_readback, prior writes may have landed: inspect current state before reconciling, never retry blindly. No automatic rollback, save, generation or deletion. The content digest covers the fields returned by GetGraphStructure, not an asset/package hash or concurrent editor lock.

**Evidence and limits:** native AddNode/ConnectNodePins/GetGraphStructure schemas and actual graph readback were inspected in the live UE 5.9 registry; a no-edit dry-run passed on an existing graph. Offline synthetic tests exercise successful and idempotent application, stale plans, ownership/scope, missing edges, parameter mismatch, implicit conversion, positions, and interrupted writes. Run `python -m unittest discover -s tools -p test_pcg_native_adapter.py -v`. Live mutation has not yet been tested on an authorized fixture; use normal production work or a separately authorized scratch graph. Additive native nodes and concrete subgraph assets are supported (see below); parameter migration and removal need separate adapters. Do not replace native reusable subgraphs with native-node approximations just to use this helper. Parameter and pin contracts are caller-supplied; the helper does not implement full Unreal property-schema/type validation. Implicit conversion nodes, unexpected parameter normalization, or missing topology cause failure rather than acceptance.


### Compose existing PCG primitives using their exact asset identities

Use the same run_native_graph adapter and planner, with class IDs of the form `Subgraph:/Mount/Folder/Asset.Asset`. The path is the actual PCGGraph asset, not a title or a guessed package path; plugin mounts are supported for sources. The destination remains an explicitly owned /Game object path. Example manifest shape (replace the source paths and edges with verified assets and pins):

```python
nodes = {
    "SpawnA": {"class": "Subgraph:" + verified_spawn_path,
               "parameters": {"seed": 42}},
    "SpawnB": {"class": "Subgraph:" + verified_spawn_path,
               "parameters": {"seed": 43}},
}
report = await run_native_graph(
    call_tool, graph_path, nodes, verified_edges, native_contracts,
    planner=plan_graph, metrics=ExecutionMetrics(),
    owned_graphs=authorized_graph_paths,
    subgraph_reader=lambda p: read_subgraph_asset(unreal, p),
)
report
```

- The adapter resolves GetGraphSchema once per distinct source path per phase, normalizes exact input/output labels and types, reads exposed parameter definitions, checks basic JSON types/fields, and invokes native AddSubgraphNode with the full source reference and JSON overrides. Native asset references, semantic ranges and nested Unreal property behavior still require domain validation; no automatic pin coercion (including Any versus a concrete type).
- Reuse the same manifest and reviewed plan_digest to apply, with the actual async check_scope callback. In addition to destination ownership, ensure that source graphs and their transitive dependencies are stable and cannot recurse into the destination. Direct self-reference is blocked automatically; transitive cycle discovery is not implemented. The helper does not edit sources. Fresh interface contracts enter the plan digest and are compared after scope checks and after writes. This is a batch-local cache, not persistent source revision management.
- Exact referenced asset identity is obtained from the reflected PCGNode settings, subgraph_instance.graph, not the GetGraphStructure display label. Reject unresolved references, graph instances as source, subgraph overrides, homonyms and mismatched readback. The same asset, overrides, and edges produce zero planned edits when repeated. No implicit conversions, migration, generation or save.
- Keep graph contracts and referenced assets available; verify reflected symbols before using read_subgraph_asset in a different engine version. If a necessary binding is absent, mark blocked rather than infer identity from display names.

**Evidence (UE 5.9):** live GetGraphSchema returned exposed properties and pins for the installed Spawn_Assets primitive. Reflected exact source paths were read from two existing instances; the adapter dry-run recognized both with one interface query, zero planned edits and zero writes. 19 offline adapter/composition tests passed using synthetic fixtures, including same-name different-path rejection, stale interface checks, parameter/pin rejection, and wrong returned asset identity. The tests are collected by the existing evals CI discovery. Live AddSubgraphNode mutation and actual output generation remain untested; use an authorized isolated fixture or normal production task. No production graph was modified.
