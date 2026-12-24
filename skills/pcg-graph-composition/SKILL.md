---
name: pcg-graph-composition
description: "Compose Unreal PCG graphs with spatial exclusions, explicit data contracts and reusable graph parameters."
---

# pcg-graph-composition

Read procedural-layout and native PCG skills. Resolve GetGraphSchema/GetNativeNodeSchema contracts before adding nodes; reuse verified static contracts rather than querying per node. See [efficient MCP execution](../unreal-mcp-workflow/references/efficient-mcp-execution.md).
- Establish shared coordinate space, seed, bounds, elevation and semantic regions. Generate road/parcel footprints before vegetation; subtract exclusions before sampling.
- Prefer explicit data flow: Create_Spline_Shape -> Compose_Areas_Exclusion -> Fill_Areas_Randomly -> Spawn_Assets. Keep ground mesh generation on its own branch.
- Use named attributes and verify domains and pin cardinality. Connect exposed parameters to their actual parameter pins, not PrimaryInput. Inspect asset-array schema and verify object references.
- Batch bounded independent edits, inspect final edges, save graph and execute the intended instance. Preserve other graphs and original assets.
- Across graphs, share explicit spatial constraints or verified disjoint regions; do not assume overlapping volumes coordinate automatically.
Evidence: a 60 m clearing and 15 m road excluded tree centers in a 200 m forest. A separate countryside graph kept 2,655 tree centers outside a central band. Canopy clearance, connected roads and general cross-graph constraint propagation were not established.


## Low-round-trip execution with Unreal Python

Python is an orchestration layer for native PCG, not a replacement generator. For repeated work, group schema-aware graph operations, parameter edits, asset reads and validation in bounded editor Python batches. Read [batching and measured examples](references/low-round-trip-execution-with-unreal-python.md) before batch writes.
- Discover actual schemas and Python bindings once, then reuse them. Compose native calls in dependency order; use compact summaries, not full graph dumps. Assert ownership and world before writes; re-read state after ambiguous results. Keep scripts resumable and target under 60 seconds; yield to the editor during long loops.
- Batch node additions with parameters, connections and inspection; do not loop through external MCP calls per generated actor or point. Keep generation and expensive captures separate when necessary.
- For additive native-node graph edits, prefer the reviewed [native batch adapter](scripts/pcg_native_adapter.py) when its documented scope fits: dry-run, review digest, verify ownership, apply, and inspect topology and parameter readback. For subgraphs or non-additive changes, use the discovered native bindings directly until the corresponding adapters are validated.

## Graph ownership and regeneration contract

Before each procedural addition or edit, inspect the owning graph, its inputs, outputs and downstream consumers. Modify the existing graph or instance parameters first; never hand-edit generated output as a persistent fix. Prefer reusable native primitive subgraphs, then native nodes if the primitive cannot express the operation. Read [ownership and regeneration](references/graph-ownership-and-regeneration-contract.md) before changing generated layers.
- Treat PCG as a spatial computation engine: use native sampling, projection, bounds, distance, union/intersection/difference, filtering, subdivision, spline and attribute operations where available. Let graph data drive transforms, mesh choice, density and placement rather than hardcoding individual results.
- Share terrain, water corridor, crossings, road hierarchy, buildable areas and exclusion inputs. Publish named data and coordinate/attribute contracts between graphs; prefer graph-derived exclusions with clearance for asset bounds, not only point centers.
- Expose meaningful reusable parameters (seed, dimensions, density, assets and constraints) and connect them to the intended nodes. Verify schema, pin types/domains and actual override values. Factor reusable branches into parameterized subgraphs instead of duplicating logic.
- Confirm cleanup completed before regeneration; execute dependencies upstream/local before downstream/core. Inspect actual node data, spawned geometry, counts, exclusions, collision and persistence; repeat generation with identical inputs and check for stale or duplicate output. Empty execution messages do not prove success. Do not manually delete invalid instances to pass acceptance.
- Direct construction is an exception: document native alternatives and concrete limitation, obtain agreement before treating it as final, and isolate non-PCG output. Authored control inputs are legitimate when consumed by graphs.

- For structured environments, derive safe buildable parcels from road/park exclusions, subdivide, inset, sample within (not necessarily centroid), and use actual building bounds as downstream decoration masks. Read [parcel and contextual decoration](references/parcel-and-contextual-decoration.md).

For significant reusable lessons, follow skill-maintenance.
