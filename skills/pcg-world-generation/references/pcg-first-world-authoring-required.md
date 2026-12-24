## PCG-first world authoring (required)

For every procedural world addition or modification, first inspect and edit the existing owning PCG graph. Prefer installed native primitives, example graphs and supported Geometry Script / Water interop; create reusable parameterized subgraphs when needed. Python is the orchestration layer, not a substitute for the procedural generator. Do not silently replace graph-generated terrain, rivers, bridges, roads, buildings or decoration with directly spawned actors or baked meshes to save calls. Explicit authored control inputs (splines, landmarks, volumes) are acceptable when consumed by graphs; distinguish them from generated outputs.

If native graph support is missing or unsuitable, document the investigated alternatives and concrete limitation before using a direct construction fallback. Keep fallback assets isolated, report them as non-PCG, and obtain user agreement before treating them as final procedural deliverables.

Acceptance requires cleanup and regeneration from saved graphs and declared inputs, with no duplicate or stale outputs; verify geometry, spatial constraints and gameplay collision. A visually correct static level is insufficient. Report graph ownership, authored inputs and exceptions for each major layer.

T8 evidence: native Biome generated 9,760 instances, including 8,543 outside the central village, with zero centers in the original exclusions. Three terrain collision traces passed. However, terrain, stream and water were directly built as Dynamic Meshes and the bridge directly spawned; these are prototypes, not graph-generated deliverables. Migrate them to graph-owned generation before claiming procedural completion. Native Geometry Script and Water interop are candidates, not yet validated solutions.

