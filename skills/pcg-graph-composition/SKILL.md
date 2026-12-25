---
name: pcg-graph-composition
description: "Compose and reconcile native Unreal PCG graphs and subgraphs with spatial constraints, parameter schemas and batched Python orchestration."
---

# pcg-graph-composition

Read procedural-layout and native PCG skills. Resolve GetGraphSchema/GetNativeNodeSchema contracts before adding nodes and reuse them. 
- Establish shared coordinate space, seed, bounds, elevation and semantic regions. Generate road/parcel footprints before vegetation; subtract exclusions before sampling.
- Prefer explicit data flow: Create_Spline_Shape -> Compose_Areas_Exclusion -> Fill_Areas_Randomly -> Spawn_Assets. Keep ground mesh generation on its own branch.
- Use named attributes and verify domains and pin cardinality. Connect exposed parameters to their actual parameter pins, not PrimaryInput. Inspect asset-array schema and verify object references.
- Batch bounded independent edits, inspect final edges, save graph and execute the intended instance. Preserve other graphs and original assets.
- Across graphs, share explicit spatial constraints or verified disjoint regions; do not assume overlapping volumes coordinate automatically.


## Low-round-trip execution with Unreal Python

Python orchestrates native PCG, not replacement generation. Batch graph edits, reads and validation. 
- Discover actual schemas and Python bindings once, then reuse them. Compose native calls in dependency order; use compact summaries, not full graph dumps. Assert ownership and world before writes; re-read state after ambiguous results. Keep scripts resumable and target under 60 seconds; yield to the editor during long loops.
- Reconcile nodes/subgraphs via [batch adapter](scripts/pcg_native_adapter.py)/planner: patch preserves unspecified content; managed_scope needs explicit scope, never deletes outside it. Updates, moves, removals/edges need dry-run review, digest, scope check and readback; resets/type replacement rejected. 

## Graph ownership and regeneration contract

Before each procedural addition or edit, inspect the owning graph, its inputs, outputs and downstream consumers. Modify the existing graph or instance parameters first; never hand-edit generated output as a persistent fix. Prefer reusable native primitive subgraphs, then native nodes if the primitive cannot express the operation. 
- Treat PCG as a spatial computation engine: use native sampling, projection, bounds, distance, union/intersection/difference, filtering, subdivision, spline and attribute operations where available. Let graph data drive transforms, mesh choice, density and placement rather than hardcoding individual results.
- Share terrain, water corridor, crossings, road hierarchy, buildable areas and exclusion inputs. Publish named data and coordinate/attribute contracts between graphs; prefer graph-derived exclusions with clearance for asset bounds, not only point centers.
- Expose meaningful reusable parameters (seed, dimensions, density, assets and constraints) and connect them to the intended nodes. Verify schema, pin types/domains and actual override values. Factor reusable branches into parameterized subgraphs instead of duplicating logic.
- Confirm cleanup completed before regeneration; execute dependencies upstream/local before downstream/core. Inspect actual node data, spawned geometry, counts, exclusions, collision and persistence; repeat generation with identical inputs and check for stale or duplicate output. Empty execution messages do not prove success. Do not manually delete invalid instances to pass acceptance.
- Direct construction is an exception: document native alternatives and concrete limitation, obtain agreement before treating it as final, and isolate non-PCG output. Repeated linear barriers (fences, rails, posts) are candidates for spline-driven PCG only if their geometry is likely to change, instance counts matter, or a graph can be validated with existing native contracts; a small fixed barrier may remain manually placed. Compare ownership, transforms, pivots, collision openings and regeneration cost rather than treating graph complexity as a goal. Authored control inputs are legitimate when consumed by graphs.

- For structured environments, derive safe buildable parcels from road/park exclusions, subdivide, inset, sample within (not necessarily centroid), and use actual building bounds as downstream decoration masks. 

For significant reusable lessons, follow skill-maintenance.

## Conditional mandatory references

Only matching rows trigger a read; follow the shared unreal-mcp-workflow protocol.

| Task condition | Required reference |
|---|---|
| Before changing graph-owned generated layers or regenerating output, MUST read | [`references/graph-ownership-and-regeneration-contract.md`](references/graph-ownership-and-regeneration-contract.md) |
| Before writing/batching PCG graph edits or reconciling managed graph scopes, MUST read | [`references/low-round-trip-execution-with-unreal-python.md`](references/low-round-trip-execution-with-unreal-python.md) |
| Before building structured parcels or decorating from building footprints, MUST read | [`references/parcel-and-contextual-decoration.md`](references/parcel-and-contextual-decoration.md) |
