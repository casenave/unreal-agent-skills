---
name: pcg-graph-composition
description: "Compose Unreal PCG graphs with spatial exclusions, explicit data contracts and reusable graph parameters."
---

# pcg-graph-composition

Read procedural-layout and native PCG skills. Inspect GetGraphSchema before adding subgraphs and GetNativeNodeSchema before adding native nodes; discover actual signatures.
- Establish shared coordinate space, seed, bounds, elevation and semantic regions. Generate road/parcel footprints before vegetation; subtract exclusions before sampling.
- Prefer explicit data flow: Create_Spline_Shape -> Compose_Areas_Exclusion -> Fill_Areas_Randomly -> Spawn_Assets. Keep ground mesh generation on its own branch.
- Use named attributes and verify domains and pin cardinality. Connect exposed parameters to their actual parameter pins, not PrimaryInput. Inspect asset-array schema and verify object references.
- Batch bounded independent edits, inspect final edges, save graph and execute the intended instance. Preserve other graphs and original assets.
- Across graphs, share explicit spatial constraints or verified disjoint regions; do not assume overlapping volumes coordinate automatically.
Evidence: a 60 m clearing and 15 m road excluded tree centers in a 200 m forest. A separate countryside graph kept 2,655 tree centers outside a central band. Canopy clearance, connected roads and general cross-graph constraint propagation were not established.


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

## Graph ownership and regeneration contract

Before each world edit, identify the owning graph and its input/output contract. Modify that graph or its instance parameters first; use native subgraphs and supported interop nodes before custom construction. Python batches schema-aware graph operations, not direct creation of final world geometry. Do not use reduced MCP round trips as justification for bypassing PCG.

Expose shared terrain, water corridor, crossing and exclusion inputs so downstream graphs consume the same spatial constraints. Prefer graph-derived exclusions over duplicating geometry as manually maintained boxes where supported. Explicit authored control inputs are allowed; generated outputs must be reproducible. Direct actor/mesh fallback requires a documented technical limitation and explicit agreement, and is not evidence of PCG generation.

Verify cleanup actually completed before regeneration, then execute upstream/local graphs before downstream/core graphs. If cleanup is asynchronous, split batches at that dependency boundary. Validate changed output data and actual instances, not merely empty execution message arrays. Do not manually delete invalid instances to pass acceptance.

T8 stream regression: 40 correctly tagged exclusion volumes were created; initial grouped generation aborted. Separate cleanup confirmed zero remaining instances, then local and core executions returned no errors but recreated 9,760 instances, including 284 centers in the water corridor. Cache invalidation is only a hypothesis; inspect actual exclusion data and Difference inputs before further retries. The stream exclusion test remains failed.

For significant reusable lessons, follow skill-maintenance.
