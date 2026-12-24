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

Detailed case studies and implementation notes: [reference](references/low-round-trip-execution-with-unreal-python.md).

## Graph ownership and regeneration contract

Detailed case studies and implementation notes: [reference](references/graph-ownership-and-regeneration-contract.md).
