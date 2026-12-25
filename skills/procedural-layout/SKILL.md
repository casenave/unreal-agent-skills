---
name: procedural-layout
description: "Build PCG layouts, Shape Grammar, procedural buildings and Geometry Script parametric meshes; validate roads, parcels and collision."
---

# Procedural layouts with PCG

Use PCG to arrange licensed existing meshes and modular kits first. Search via asset-discovery before fabricating complex buildings, furniture, vegetation or props. Greybox, roads and genuinely parametric structures are valid; obtain user approval before complex custom 3D modeling.
Discover native PCG schemas, pins and graph capabilities. Use an owned validation level; preserve concurrent edits and licensed assets. Mark proxies as blockout.
- Define seed, bounds, units, coordinate space, road/parcel rules and asset dimensions. Isolate each graph stage; inspect actual point data and generated geometry, not just graph acceptance.
- For organic layouts use [constraint-driven placement](references/constraint-placement.md): relations/exclusions before coordinates.
- Regenerate twice with identical inputs; compare counts, transforms, ownership and geometry. Remove only proven generated output; never delete unrelated actors. Reconcile after timeouts before retrying.
- Check mesh pivots, bounds, scale, collision, openings, material slots and navigation. Validate modular kits at player scale, including multi-storey interiors, stairs and actual traversal in PIE. Do not equate navmesh existence with reachability.
- Choose persistent editor generation versus runtime streaming deliberately; validate runtime activation/cleanup and cost separately.


For significant reusable lessons, follow skill-maintenance.

## Conditional mandatory references

Only matching rows trigger reads.

| Task condition | Required reference |
|---|---|
| Before placing organic layouts with semantic relations or exclusions, MUST read | [`references/constraint-placement.md`](references/constraint-placement.md) |
| Before building a regenerable spline-driven enclosure or boundary that excludes building footprints, MUST read | [`references/spline-enclosure.md`](references/spline-enclosure.md) |
| Before selecting an indexed procedural-layout procedure, MUST read | [`references/detailed-workflow.md`](references/detailed-workflow.md) |
| Before diagnosing missing attributes or invalid generated geometry, MUST read | [`references/diagnostics.md`](references/diagnostics.md) |
| Before inspecting or repairing PCG output provenance, MUST read | [`references/generated-provenance.md`](references/generated-provenance.md) |
| Before authoring an in-engine modular kit via Geometry Script, MUST read | [`references/geometry-script-kit-authoring.md`](references/geometry-script-kit-authoring.md) |
| Before generating modular buildings, ISM/HISM or multistorey structures, MUST read | [`references/modular-building-generators.md`](references/modular-building-generators.md) |
| Before validating navigation coverage or connectivity, MUST read | [`references/navmesh-verification.md`](references/navmesh-verification.md) |
| Before designing the initial PCG stages or attribute flow, MUST read | [`references/pcg-data-flow.md`](references/pcg-data-flow.md) |
| Before checking deterministic regeneration or cleanup, MUST read | [`references/pcg-idempotence-checks.md`](references/pcg-idempotence-checks.md) |
| Before creating/editing PCG Shape Grammar graphs, MUST read | [`references/pcg-shape-grammar.md`](references/pcg-shape-grammar.md) |
| Before replacing assets or repairing graph generation output, MUST read | [`references/regeneration-and-repair.md`](references/regeneration-and-repair.md) |
| Before selecting a native shape grammar or modular building workflow, MUST read | [`references/shape-grammar-overview.md`](references/shape-grammar-overview.md) |
