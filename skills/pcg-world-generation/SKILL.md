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
Evidence: UE 5.9 editor benchmark generated a 200 m forest, a 1 km medieval city and a 2 km countryside composition. This establishes editor generation, not runtime streaming, artistic quality or playability.

## Biome Core on non-Landscape surfaces (UE 5.9)
- Read the installed `PCGBiomeCore` and refinement skills, confirm the destination and preserve plugin originals. Duplicate concrete biome definition, asset and generator data; prefer a graph **instance** over copying the generator graph when only parameters change.
- Verified via Unreal Python: create a `PCGGraphInstance` with `PCGGraphInstanceFactory`, assign its `graph` editor property to `TPL_BiomeCore_Generator_Advanced`, then use `PCGGraphParametersHelpers.set_bool_parameter(instance, "EnableWorldRayHitQuery", True)` and `set_double_parameter(instance, "PointsPerSquareMeter", density)`. Read back overrides and confirm the parent remains unchanged; point the generator asset to the instance. The no-Landscape ray-hit generator produced 2,510 candidate points on collidable Dynamic Mesh village terrain at 0.30 points/m²; the corrected local/core pipeline later spawned 997 mesh instances.
- Inspect actual **scaled** box extents and actor scale, not just `box_extent`. In the tested Blueprint defaults, the core box component had relative scale (512,512,128), and exclusion actors spawned at actor scale (5,5,5). Correct component extents for the real scale, keep actor scale at one and verify world bounds. Disable blocking collision on non-gameplay volumes.
- Debug by inspecting the live graph connections and correct output pin labels in `GetNodeDataView` (e.g. LocalBiomeCore generator loop `SampledPoints`, root asset table `AssetTable`, Difference `Out`). A nonzero candidate count followed by zero Difference output localizes the failure to exclusions, without proving its cause; do not claim a biome is validated until generated mesh instances, exclusions and regeneration have been checked. Keep a working reference decoration intact until the replacement passes.
- Verified box-only workaround: duplicate `LocalBiomeCore` into project content, disconnect only the two spline-derived Difference inputs (`BoundsModifier_2.Out` and `FilterDataByType_7.InsideFilter`) and retain `FilterByType_8.InsideFilter` for primitives. Isolate inputs one at a time: without differences 2,510 points survived, with only primitive differences 997 survived, and core spawned 997 collision-free instances with no instance centers inside the 23 exclusion boxes. This is a workaround for the tested graph, not a diagnosis of the spline-path root cause; do not apply it to worlds needing spline exclusion without an alternative.
- When assigning the copied local graph to a biome volume component, restore its `LocalBiomeCache` override to `/PCGBiomeCore/Core/BiomeLocalCache_Volume` using `PCGGraphParametersHelpers.set_object_parameter`, and set `LocalPreview=false`. Execute local volume before master core. Saving and reopening, spline compatibility, automatic invalidation after editing an exclusion extent, non-flat terrain and packaged play remain unvalidated; a temporary extent change did not change instance count in the tested regeneration, so explicitly verify changed spatial inputs and cache refresh rather than promising automatic updates.

For significant reusable lessons, follow skill-maintenance.
