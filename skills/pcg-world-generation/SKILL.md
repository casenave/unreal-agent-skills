---
name: pcg-world-generation
description: "Generate Unreal worlds using PCG, Landscape, terrain, rivers and Water System; integrate World Partition, Data Layers, HLOD and biomes."
---

# pcg-world-generation

Read procedural-layout and native PCG generation before editing. Discover plugins, examples and schemas. Reuse or duplicate matching graphs into project content; never edit engine/plugin originals.
- Define seed, world bounds in centimeters, road hierarchy, density per square meter and target platform. Start with a small owned validation level.
- Inspect graph structure and schema; prefer PCG Primitives subgraphs over reinventing native operations. Expose meaningful parameters and verify instance overrides.
- Duplicate a level only when needed. Save the new level asset before loading it: in UE 5.9 a dirty duplicated map blocked LoadLevel even when the previous map was saved.
- Spawn graphs with bounds covering intended geometry. Check execution sources, execute and inspect messages. Stop on generation errors unless explicitly authorized to diagnose.
- Use pcg-graph-composition for multi-layer worlds and pcg-validation-optimization for acceptance. Keep greybox separate from final art.
Evidence: UE 5.9 editor forest/settlement benchmarks do not prove runtime streaming, appearance or playability.

## PCG-first world authoring (required)

PCG is the primary world-building engine, not merely a scatterer. For each procedural change, first inspect/edit the owning graph or parameters; if absent, seek a native graph-owned solution before final geometry. Never silently substitute Python-built meshes, hand-placed actors or baked output to reduce calls.
- Discover and exploit installed PCG Primitives, examples, Shape Grammar, Biome Core, MeshPartition/terrain, spline and spatial operators, and supported Geometry Script/Water interop as appropriate. Verify live contracts; availability and suitability vary by engine/plugins. Prefer primitives, then native nodes, then reusable custom subgraphs when needed. Do not claim untested interop works.
- Plan world layers around shared semantic inputs: terrain and elevations, waterways and crossings, roads, parcels/building footprints, vegetation, props, surface materials and exclusions. Derive downstream constraints from upstream data. Use asset-first licensed reuse; let native PCG assemble and transform compatible assets and generate parametric geometry.
- Design for changes of scale, seed, architecture and biome via graph parameters and reusable subgraphs. Use spatial data, attributes and rules for coherent variation; avoid per-instance hand placement. Consider native instancing, partitioning and runtime generation; route animated foliage distance policies to performance-profiling; measure gains.
- Use Python to batch discovery, native graph edits, parameter overrides, generation and readbacks as described in pcg-graph-composition. Python must orchestrate rather than replace the procedural generator.
- Authored control inputs (splines, landmarks, volumes) are allowed; distinguish them from final generated output. If native support is missing or unsuitable, document what was investigated and the concrete limitation. Isolate fallback assets, label non-PCG prototypes and obtain user agreement before accepting them as final deliverables.
- Acceptance requires cleanup and regeneration from saved graphs and declared inputs, no stale/duplicate outputs, verified geometry, spatial constraints and gameplay collision/traversal. Check visuals and target-platform performance separately. Report ownership, inputs, exceptions, measured evidence and unvalidated properties for each layer.

For significant reusable lessons, follow skill-maintenance.


## Conditional mandatory references

Only matching rows trigger a read; follow the shared unreal-mcp-workflow protocol.

| Task condition | Required reference |
|---|---|
| Before editing Biome Core on non-Landscape geometry, MUST read | [`references/biome-core-on-non-landscape-surfaces-ue-5-9.md`](references/biome-core-on-non-landscape-surfaces-ue-5-9.md) |
| Before authoring Landscape terrain, heightmaps, layers, Water Bodies, rivers or water splines, MUST read | [`references/native-terrain-water.md`](references/native-terrain-water.md) |
| Before diagnosing invisible or distance-dependent native water, MUST read | [`references/landscape-water-integration.md`](references/landscape-water-integration.md) |
| Before configuring World Partition, Data Layers, HLOD or PCG streaming, MUST read | [`references/native-world-partition.md`](references/native-world-partition.md) |
| Before accepting/migrating direct-construction prototypes or authoring animated PCG vegetation, MUST read | [`references/pcg-first-world-authoring-required.md`](references/pcg-first-world-authoring-required.md) |
| Before extending a world in tiles or validating peripheral seams, MUST read | [`references/tiled-extension.md`](references/tiled-extension.md) |
