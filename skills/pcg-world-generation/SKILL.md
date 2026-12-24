---
name: pcg-world-generation
description: "Generate forests, roads, cities and large procedural Unreal worlds using native PCG examples and primitives."
---

# pcg-world-generation

Read procedural-layout and the native PCG generation skill before editing. Discover installed plugins, example assets and live tool schemas. Reuse a matching graph or duplicate the closest example into project content; never edit engine/plugin originals.
- Define seed, world bounds in centimeters, road hierarchy, density per square meter and target platform. Start with a small owned validation level.
- Inspect graph structure and schema; prefer PCG Primitives subgraphs over reinventing native operations. Expose meaningful parameters and verify instance overrides.
- Duplicate a level only when needed. Save the new level asset before loading it: in UE 5.9 a dirty duplicated map blocked LoadLevel even when the previous map was saved.
- Spawn graph instances with bounds covering the intended geometry. Check execution sources, execute and inspect returned messages. Stop on generation errors unless explicitly authorized to diagnose.
- Use pcg-graph-composition for multi-layer worlds and pcg-validation-optimization for acceptance. Keep greybox separate from final art.
Evidence: UE 5.9 editor benchmarks generated forests and settlements; these do not prove runtime streaming, appearance or playability.

## Biome Core on non-Landscape surfaces (UE 5.9)

For biome work read the installed Biome Core/refinement skills and [tested non-Landscape recipes and limitations](references/biome-core-on-non-landscape-surfaces-ue-5-9.md) before editing. Prefer owned graph instances for overrides. Verify scaled bounds, nonblocking input volumes, sampling, cache refresh, exclusion data and local-before-core execution. Keep the existing working decoration until the replacement passes.

## PCG-first world authoring (required)

PCG is the primary procedural world-building engine, not merely a vegetation scatterer. For every procedural world addition or modification, first inspect the owning graph and edit it or its parameters. If a layer has no graph, seek a native graph-owned solution before creating final geometry. Do not silently substitute Python-built meshes, manually placed actors or baked outputs to reduce calls.
- Discover and exploit installed PCG Primitives, examples, Shape Grammar, Biome Core, MeshPartition/terrain, spline and spatial operators, and supported Geometry Script/Water interop as appropriate. Verify live contracts; availability and suitability vary by engine/plugins. Prefer primitives, then native nodes, then reusable custom subgraphs when needed. Do not claim untested interop works.
- Plan world layers around shared semantic inputs: terrain and elevations, waterways and crossings, roads, parcels/building footprints, vegetation, props, surface materials and exclusions. Derive downstream constraints from upstream data. Use asset-first licensed reuse; let native PCG assemble and transform compatible assets and generate parametric geometry.
- Design for changes of scale, seed, architecture and biome via graph parameters and reusable subgraphs. Use spatial data, attributes and rules for coherent variation; avoid per-instance hand placement. Consider native instancing, partitioning and runtime generation only when supported and appropriate to the target platform; measure cost rather than assuming gains.
- Use Python to batch discovery, native graph edits, parameter overrides, generation and readbacks as described in pcg-graph-composition. Python must orchestrate rather than replace the procedural generator.
- Authored control inputs (splines, landmarks, volumes) are allowed; distinguish them from final generated output. If native support is missing or unsuitable, document what was investigated and the concrete limitation. Isolate fallback assets, label non-PCG prototypes and obtain user agreement before accepting them as final deliverables.
- Acceptance requires cleanup and regeneration from saved graphs and declared inputs, no stale/duplicate outputs, verified geometry, spatial constraints and gameplay collision/traversal. Check visuals and target-platform performance separately. Report ownership, inputs, exceptions, measured evidence and unvalidated properties for each layer.

Read [PCG-first contract and T8 evidence](references/pcg-first-world-authoring-required.md) before accepting or migrating a direct-construction prototype.

- Expand by extending the domain, not scaling the existing playable core. Read [tiled extension and seam checks](references/tiled-extension.md) for the observed fallback prototype and graph-based peripheral sampling.

For significant reusable lessons, follow skill-maintenance.


For World Partition, Data Layers, Level Instances, HLOD and PCG streaming integration, load [large-world architecture](references/native-world-partition.md) only when necessary. Do not assume packaged WASM support.
