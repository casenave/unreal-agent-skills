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

Detailed case studies and implementation notes: [reference](references/biome-core-on-non-landscape-surfaces-ue-5-9.md).

## PCG-first world authoring (required)

Detailed case studies and implementation notes: [reference](references/pcg-first-world-authoring-required.md).
