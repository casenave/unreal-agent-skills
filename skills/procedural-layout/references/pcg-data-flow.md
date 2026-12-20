# Initial workflow


# Procedural layouts with PCG

Use the native PCG editor subsystem when available. Discover current graph schemas, node types and pins before authoring; node display names and overrides may differ by version. Preserve existing levels and competing agents' edits. Work in a dedicated validation level, and use existing, licensed assets first. Mark proxy geometry as blockout, not finished art.

## Build and isolate the data flow

- Read the graph structure, execution source and generation diagnostics. Inspect node output data types, sample elements and counts before adding the next dependency. A successful tool call is not a successful generation.
- Keep roads/plazas and parcel population in separate branches. For a rectangular layout, a verified alternative to spline helper primitives that require missing metadata is native Create Polygon 2D → Offset Polygon → Polygon Operation (difference) → Spline To Mesh → Set Materials On Dynamic Mesh → Spawn Dynamic Mesh. Select the appropriate polygon operands and inspect actual world-space coverage. Do not invent missing metadata merely to silence diagnostics.
- For parcel occupancy, prefer points rather than spline metadata: Create Points Grid → distance from center → Density Filter (exclude the plaza) → Random Choice → a verified asset-spawning graph. Check the density/radius semantics against actual point positions. Use the remaining points for complementary decoration.
- The grid cell size should derive from overall size / count. In UE 5.9, a 20000 cm extent divided by 6 produced off-center samples due to floating-point rounding; subtracting 0.00001 cm from the computed cell size restored the expected 6×6 centered points. This is a tested workaround for that case, not a universal epsilon: verify first/last coordinates, dimensions and count for other extents.
- Wire user parameters to actual supported overrides, not merely graph parameter declarations. Random Choice accepted Seed and FixedNumber overrides on point data. Derive plot width from cell size minus twice the sum of road half-width and building inset; use the actual asset footprint and pivot when computing scale and vertical placement.

## Native PCG capability routing
Before extending a procedural generator, discover native PCG skills for graph authoring, shape grammar, runtime generation, debugging and performance. Choose editor generation versus runtime streaming according to the actual need; do not convert deterministic persistent generation into a runtime system without approval. Use the existing measured geometry/idempotence gates for both when applicable; validate runtime activation/cleanup separately in an owned session and use performance-profiling for cost. Treat native skill names and graph schema as version-dependent; never overwrite the existing evidence with community recipes.
