---
name: procedural-layout
description: "Build and diagnose parameterized Unreal PCG layouts, polygon roads and deterministic parcel placement; validate real generated geometry and gameplay."
---

# Procedural layouts with PCG

Use PCG to arrange licensed existing meshes and modular kits first. Search via asset-discovery before fabricating complex buildings, furniture, vegetation or props. Greybox, roads and genuinely parametric structures are valid; obtain user approval before complex custom 3D modeling.
Discover native PCG schemas, pins and graph capabilities. Use an owned validation level; preserve concurrent edits and licensed assets. Mark proxies as blockout.
- Define seed, bounds, units, coordinate space, road/parcel rules and asset dimensions. Isolate each graph stage; inspect actual point data and generated geometry, not just graph acceptance.
- For organic layouts use [constraint-driven placement](references/constraint-placement.md): relations/exclusions before coordinates.
- Regenerate twice with identical inputs; compare counts, transforms, ownership and geometry. Remove only proven generated output; never delete unrelated actors. Reconcile after timeouts before retrying.
- Check mesh pivots, bounds, scale, collision, openings, material slots and navigation. Validate modular kits at player scale, including multi-storey interiors, stairs and actual traversal in PIE. Do not equate navmesh existence with reachability.
- Choose persistent editor generation versus runtime streaming deliberately; validate runtime activation/cleanup and cost separately.

## On-demand references
Use the [procedure index](references/detailed-workflow.md) to load only the files needed before acting.
- [pcg-idempotence-checks.md](references/pcg-idempotence-checks.md)
- [pcg-shape-grammar.md](references/pcg-shape-grammar.md)
- [geometry-script-kit-authoring.md](references/geometry-script-kit-authoring.md)
- [navmesh-verification.md](references/navmesh-verification.md)

- For buildable parcels and downstream decoration, use pcg-graph-composition's parcel reference: native subdivision, safe inset sampling, actual footprint and entrance constraints, multi-seed audits.

For significant reusable lessons, follow skill-maintenance.
