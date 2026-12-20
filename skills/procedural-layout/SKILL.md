---
name: procedural-layout
description: "Build and diagnose parameterized Unreal PCG layouts, polygon roads and deterministic parcel placement; validate real generated geometry and gameplay."
---

# Procedural layouts with PCG

Use PCG to arrange licensed existing meshes and modular kits first. Search via asset-discovery before fabricating complex buildings, furniture, vegetation or props. Greybox, roads and genuinely parametric structures are valid; obtain user approval before complex custom 3D modeling.
Discover native PCG schemas, pins and graph capabilities. Use an owned validation level; preserve concurrent edits and licensed assets. Mark proxies as blockout.
- Define seed, bounds, units, coordinate space, road/parcel rules and asset dimensions. Isolate each graph stage; inspect actual point data and generated geometry, not just graph acceptance.
- Regenerate twice with identical inputs; compare counts, transforms, ownership and geometry. Remove only proven generated output; never delete unrelated actors. Reconcile after timeouts before retrying.
- Check mesh pivots, bounds, scale, collision, openings, material slots and navigation. Validate modular kits at player scale, including multi-storey interiors, stairs and actual traversal in PIE. Do not equate navmesh existence with reachability.
- Choose persistent editor generation versus runtime streaming deliberately; validate runtime activation/cleanup and cost separately.
- Before authoring or repairing PCG, read the relevant detailed procedure below; for modular generators and async Python read the corresponding evidence sections before execution.

## Required on-demand procedures
Read [detailed workflow and retained evidence](references/detailed-workflow.md) for the applicable operation before acting. Load only relevant sections when supported.
- [pcg-idempotence-checks.md](references/pcg-idempotence-checks.md)
- [pcg-shape-grammar.md](references/pcg-shape-grammar.md)
- [geometry-script-kit-authoring.md](references/geometry-script-kit-authoring.md)
- [navmesh-verification.md](references/navmesh-verification.md)

For reusable lessons follow skill-maintenance.
