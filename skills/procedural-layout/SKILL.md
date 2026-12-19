---
name: procedural-layout
description: "Build and diagnose parameterized Unreal PCG layouts, polygon roads and deterministic parcel placement; validate real generated geometry and gameplay."
---

# Procedural layouts with PCG

Use the native PCG editor subsystem when available. Discover current graph schemas, node types and pins before authoring; node display names and overrides may differ by version. Preserve existing levels and competing agents' edits. Work in a dedicated validation level, and use existing, licensed assets first. Mark proxy geometry as blockout, not finished art.

## Build and isolate the data flow

- Read the graph structure, execution source and generation diagnostics. Inspect node output data types, sample elements and counts before adding the next dependency. A successful tool call is not a successful generation.
- Keep roads/plazas and parcel population in separate branches. For a rectangular layout, a verified alternative to spline helper primitives that require missing metadata is native Create Polygon 2D → Offset Polygon → Polygon Operation (difference) → Spline To Mesh → Set Materials On Dynamic Mesh → Spawn Dynamic Mesh. Select the appropriate polygon operands and inspect actual world-space coverage. Do not invent missing metadata merely to silence diagnostics.
- For parcel occupancy, prefer points rather than spline metadata: Create Points Grid → distance from center → Density Filter (exclude the plaza) → Random Choice → a verified asset-spawning graph. Check the density/radius semantics against actual point positions. Use the remaining points for complementary decoration.
- The grid cell size should derive from overall size / count. In UE 5.9, a 20000 cm extent divided by 6 produced off-center samples due to floating-point rounding; subtracting 0.00001 cm from the computed cell size restored the expected 6×6 centered points. This is a tested workaround for that case, not a universal epsilon: verify first/last coordinates, dimensions and count for other extents.
- Wire user parameters to actual supported overrides, not merely graph parameter declarations. Random Choice accepted Seed and FixedNumber overrides on point data. Derive plot width from cell size minus twice the sum of road half-width and building inset; use the actual asset footprint and pivot when computing scale and vertical placement.

## Diagnostics and verification

- The spline helper pipelines encountered missing @Data.TagsBackedUp and HoleIndex attributes in a UE 5.9 village graph. Replacing the failing branches with the native polygon and point pipelines above produced zero generation diagnostics; the errors are observations for this graph, not universal defects.
- Spline To Mesh followed by Spawn Dynamic Mesh may produce unexpected world-space placement when the supplied mesh is local-space. Inspect spawned component bounds and transforms as well as mesh data. A failed per-plot extrusion in the validation graph was replaced by instanced static-mesh volumes at point locations; arbitrary extrusion transforms remain unvalidated.
- Test at least two seeds, repeat one identical configuration, and change a count or dimension. Verify equal seed/configuration repeats positions; other seeds can produce different positions while preserving the requested count when enough points exist. Inspect counts before and after plaza filtering and complementary occupancy.
- UE 5.9 evidence: a 200×200 m, 6×6 grid returned 36 points, 32 outside the central exclusion, 25 building proxies, and 7 trees. The point count, positions, generated instance count and blocking collision were inspected. A separate 5×5 test produced 25 grid points and 20 selected building points. These are regression examples, not required layout sizes.
- Capture the real editor viewport and a first-person PIE view. Confirm visual coverage and clipping, then test AZERTY input (Z to move forward) and verify actual camera displacement. Stop only the PIE session you started. A simple walk test is not a NavMesh or full collision test.
- Save only the intended graph and level after checking dirty packages; report generation diagnostics, counts, visual observations and unresolved gaps (e.g. actual art, interiors, navigation, full collision testing).
