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

## Regeneration and asset replacement

- After editing a graph that is already attached to a level component, do not assume edits or saves regenerate the world. In UE 5.9, `PCGComponent.regenerate_in_editor` is a property, not an action: setting it true does not trigger generation, and a component with a generate-on-load trigger does not regenerate on editor map reload. The validated editor generation path is the engine console command `pcg.BuildComponents -GenerateComponentEditingModeNormal=true`, which builds through the component execution source with a valid target actor.
- Transient graph execution (`ExecuteTransientGraphAsync`) can prove graph logic spawns assets, but its execution source reports "Invalid target actor" for Spawn Dynamic Mesh and static-mesh spawner nodes, and its actors are not the persisted generated set. Do not use it as the persistence path; after transient runs, inspect which node-owned outputs (roads, static-mesh decoration) are missing or broken in the world.
- Deleting a Blueprint asset deletes every placed instance of that class and nulls object references held in graph parameters (for example an asset spawner's assets array). Recreating the asset at the same path restores class resolution, but the graph asset array must be re-set and the graph regenerated; then verify per-class instance counts and re-capture.
- When building Blueprints from temporary actors, `CreateFromActor` resets the root component transform: the root is the actor transform, its relative location/scale do not survive, and a root mesh can become a default 100 cm block. Child StaticMeshComponents keep their relative transforms. Put every positioned/scaled part on child components; clear the root mesh to None if it should carry no geometry. A part placed on the root loses its offset after creation (half-buried props, missing floor slabs, a leftover block inside doorways). Verify a freshly spawned class instance's mesh-component AABB after creation, after map reload and after regeneration.
- Do not assume a basic-shape pivot or centre: read `StaticMesh.get_bounds()` (origin and box_extent) for the actual asset/version and transform all eight bounds corners by the component world transform. In UE 5.9 `/Engine/BasicShapes/Cube` measured origin 0, box_extent 50 (centred, span [-50, 50]); an assumed corner pivot produces phantom overlap and wall-penetration models. Also, `actor.get_actor_bounds()` includes editor-only components such as the hidden BillboardComponent PCG may add; build validation AABBs from StaticMeshComponents with a non-null mesh.

## Blueprint variants and geometry repair

- When a PCG graph spawns Blueprint actors, the Blueprint asset's component set is the source of truth for part geometry, not the placed instances. Repair defects at the asset (rebuild the Blueprint from a temporary actor with corrected child components, compile, save), then regenerate through the PCG component; do not hand-edit spawned instances because regeneration replaces them. Deleting a Blueprint asset also removes its placed instances; expect to regenerate and re-verify counts, graph parameters, materials and transforms afterwards.
- Inspect rendered images for open silhouettes and contact defects: missing gable ends above wall tops (sky or interior visible through the roof gap), walls floating above the ground (mesh min Z above ground), half-buried props, or stray geometry at ground level/doorways from a leftover root mesh. Add the missing closure geometry as a child component (a gable triangle can be filled with a triangular prism/wedge scaled so its slope follows the roof underside) or move the part off the root, then regenerate and recapture the same poses.
- After regeneration, scan every material slot on every StaticMeshComponent for None / WorldGridMaterial / DefaultMaterial, verify per-class counts and mesh-only min Z (ground contact), and check required component sets on freshly spawned instances. Record these checks with the digest rather than relying on a few screenshots.

## Generated-actor provenance and idempotence

- Owned PCG output lives under the component's generated folder (one folder per component, named after it). Check provenance before trusting any count: list generated actors, read each one's folder path and the generated-actors tag. UE 5.9 evidence: 32 actors tagged as generated sat at the root folder instead of the component's generated folder; `PCGComponent.cleanup(True)` removed only the 3 actors inside the owned folder, and the next generation pass (`PCGToolset.ExecuteGraphInstance` or any other generate trigger) added a fresh 32, so every generated element existed twice. Removing the orphans is the repair only; the workflow fix is to regenerate through the owning component so its output stays in the generated folder, and to check the folder of tagged actors after every hand edit or merge.
- Before deleting orphaned generated actors, prove the pairing: compare each orphan to a fresh generated actor by full signature (class, translation, yaw, scale, AABB) and require exact equality; record the comparison with the deletion.
- Idempotence gate, independent of actor names and GUIDs: with the graph attached to the component and a fixed seed, run at least three cleanup → generate → wait-for-idle cycles. After each cycle measure per-class counts, transforms, duplicate signatures, cross-class AABB overlaps, and the tagged actors left right after cleanup. Hash the sorted signature list (class, rounded location/rotation/scale, AABB) and require an identical digest across cycles. UE 5.9 evidence (6×6 grid, seed 42, 25 houses + 4 trees + 3 barrels + 1 fence generated from the graph): three cycles with one digest, 0 duplicates, 0 cross-class overlaps, 0 tagged residual after cleanup. Re-runnable steps and a code skeleton: [idempotence checks](references/pcg-idempotence-checks.md).
- Validate after save and a real map reload, not only in the live session. Generate-on-load can respawn actors with new names/labels; compare the name-independent mesh-signature digest before and after reload and require equality when content did not change. In UE 5.9, reloaded PCG-generated actors carried an extra hidden editor-only BillboardComponent (EmptyActor sprite, hidden_in_game), which inflated `actor.get_actor_bounds()` to ±128 cm on every actor; mesh-only AABB signatures excluded it and stayed identical. Re-check class counts, provenance folders, materials, navmesh summary and paths after reload, and run a new cleanup/generate cycle to confirm fixes survive regeneration.
- When an expected element is missing from a graph's output, add it to the graph (nodes, subgraph spawner, pin connections), confirm the new edges with the graph structure query and regenerate; do not place actors by hand, since hand-placed actors are not owned by the component and break cleanup. Pin-connection calls can return an empty value on success: re-read the graph structure and check the edge and node positions.
- Do not report a layout difference as a generation error before re-measuring with the deterministic signature digest. A random-choice layout at fixed seed reproduced exactly across cycles (house variants 9/7/6/3 each time), so an earlier hand count was the error, not the generator; the report must state the measured distribution.

## Shape grammar and modular building kits

- Native Shape Grammar is the PCGPrimitives framework: `BP_ShapeGrammarDefinition` and `BP_ShapeGrammarRule` data assets consumed by the `Assign_ShapeGrammarDefinition` primitive along a spline. The primitive is NOT a native node; add it with `AddSubgraphNode` and read the engine skill through `ToolsetRegistry.AgentSkillToolset` (`ListSkills`, then `GetSkills` on the `Skill_PCGShapeGrammarDefinition` entry). It fills facades, roads and bands; it does not build multi-storey interiors, floors with stair openings, stairs, roofs or collision by itself. For a full building generator plan a hybrid (grammar for facade/module sequences, deterministic builder for the rest) and report the split. Syntax, asset model and pitfalls: [shape grammar](references/pcg-shape-grammar.md).
- Kit meshes built in-engine need explicit simple collision: `create_new_static_mesh_asset_from_mesh` with `enable_collision=True` leaves BodySetup with no shapes. Collect `append_box_with_collision` results on a separate collision DynamicMesh, combine them with `combine_simple_collision_array` and apply with `set_simple_collision_of_static_mesh`; give door modules per-piece boxes (piers + lintel) so the doorway stays passable, and a single solid box for window modules. UE 5.9 class names, material assignment and prism cooking: [geometry-script kit authoring](references/geometry-script-kit-authoring.md).
- Keep single `execute_python` calls short when batch-creating assets: dozens of meshes with collision in one call blocks the game thread long enough for the MCP transport to drop the session, and the call's result is lost. Build a few assets per call, write the manifest incrementally, and re-read the Asset Registry/manifest after a dropped call before redoing work.
- The editor host is often not the agent host: write scripts into the project with `FileSystemToolset.WriteTextFile` (`<Project>/Saved/<...>/*.py`) and run them via `exec(compile(open(path).read(), path, 'exec'), ns)` in `execute_python`; patch long scripts on the host with `EditTextByAnchor` rather than resending them.
- A generator that must expose parameters can carry them as graph parameters on a PCG graph attached to one PCG volume per building, with the builder reading the instance params and owning its own tagged, cleanable output; whatever path is used, verify that each parameter changes the produced geometry rather than only the declaration.

## Diagnostics and verification

- The spline helper pipelines encountered missing @Data.TagsBackedUp and HoleIndex attributes in a UE 5.9 village graph. Replacing the failing branches with the native polygon and point pipelines above produced zero generation diagnostics; the errors are observations for this graph, not universal defects.
- Spline To Mesh followed by Spawn Dynamic Mesh may produce unexpected world-space placement when the supplied mesh is local-space. Inspect spawned component bounds and transforms as well as mesh data. A failed per-plot extrusion in the validation graph was replaced by instanced static-mesh volumes at point locations; arbitrary extrusion transforms remain unvalidated.
- Test at least two seeds, repeat one identical configuration, and change a count or dimension. Verify equal seed/configuration repeats positions; other seeds can produce different positions while preserving the requested count when enough points exist. Inspect counts before and after plaza filtering and complementary occupancy.
- UE 5.9 evidence: a 200×200 m, 6×6 grid returned 36 points, 32 outside the central exclusion, 25 building proxies, and 7 trees. The point count, positions, generated instance count and blocking collision were inspected. A separate 5×5 test produced 25 grid points and 20 selected building points. These are regression examples, not required layout sizes.
- Capture the real editor viewport and a first-person PIE view. Confirm visual coverage and clipping, then test AZERTY input (Z to move forward) and verify actual camera displacement. Stop only the PIE session you started. A simple walk test is not a NavMesh or full collision test.
- Before movement acceptance, confirm a collidable ground surface exists under the spawn point: in PIE the pawn's z must stabilize instead of falling. A village graph that spawns buildings over an empty void passes visual captures while silently failing walk and collision tests. For collision acceptance, approach a building wall along its actual world-space normal (spawned actors carry random yaw) and verify the pawn stops at wall face plus capsule radius.
- Read-only navigation queries distinguish "navigation system active" from "a navmesh covering the village exists". `NavMeshBoundsVolume` bounds prove intent only; read the navmesh data summary (tileCount, activeTileCount, navmeshBounds, runtimeGeneration), then prove coverage numerically: sample a regular ground grid, exclude obstacle footprints inflated by an agent margin, project the rest, and run complete FindPath queries to far corners. UE 5.9 evidence: 2883 tiles, 1083 active, bounds ±15808 cm, projection 3211/3211 (100%) and 808/808 sampled free points, far paths 27899/28167/14650 cm; in PIE `activeTileCount` read 0 while tileCount stayed 2883 and projection/FindPath succeeded with identical lengths — judge by projection and paths, never by one counter. An abnormally small navmesh bounds/tile count indicates the navmesh was built from missing or outdated geometry; rebuild navigation after geometry changes. PIE play-world refs are accepted by NavMeshToolset (`/Game/<dir>/UEDPIE_0_<Map>.<Map>` + `:PersistentLevel.RecastNavMesh-Default`). Full procedure: [navmesh verification](references/navmesh-verification.md).
- Save only the intended graph and level after checking dirty packages; report generation diagnostics, counts, visual observations and unresolved gaps (e.g. actual art, interiors, navigation, full collision testing).

## Modular building generators: ISM, validation and multi-storey interiors

- **Validate a module kit before generating.** Measure every module's real bounds, pivot and
  collision (review `get_bounds()` and the simple-collision element counts). Define one grid
  convention (module width, wall thickness, floor height, pivot at base centre with a known outward
  normal) and use it in both the planner and the validator. Door/window apertures must be modelled as
  real geometry gaps with matching collision boxes around them, not as decals; keep decorative trim
  without collision and keep wall-base plinths out of door cells (a 40 cm plinth in front of a door
  blocks both the character step and the navmesh even though the aperture itself is open).
- **Split planning from placement.** A pure-Python planner that returns deterministic module
  transforms (mesh, location, roll/pitch/yaw, scale) can be unit-tested offline (determinism, per-seed
  invariants, parameter sensitivity, invalid-config clamping) and then consumed by a thin Unreal
  builder. Keep the parameter validation explicit: snap to the grid, clamp ranges, reject or clamp
  unsupported combinations (for example multi-storey accessible buildings need enough width for two
  stair strips plus landing cells) and surface the warnings in the manifest.
- **ISM-per-building without per-building Blueprints.** One Blueprint per style, built by code: add
  `InstancedStaticMeshComponent` subobjects through `SubobjectDataSubsystem.add_new_subobject`
  (`AddNewSubobjectParams`: parent handle, `new_class`, `blueprint_context`), rename them, then set
  the template mesh/collision on the object returned by
  `SubobjectDataBlueprintFunctionLibrary.get_object(k2_find_subobject_data_from_handle(h))`; compile,
  save, and verify on a freshly spawned instance that every component carries its mesh. In UE 5.9,
  `component.set_collision_enabled(...)` exists while the `collision_enabled` / `collision_profile_name`
  properties are not readable through `get_editor_property`; use the setters.
- **Store instances in the actor's local space.** Put the building origin and yaw on the actor and
  call `add_instances(transforms, world_space=False)` with local transforms; in UE 5.9
  `world_space=True` stored transforms without subtracting the actor pose (double offset). Verify by
  reading back `get_instance_transform(i, True)` against planned world coordinates.
- **Deleting and recreating a mesh asset nulls Blueprint template references.** After regenerating a
  kit module, walk the style Blueprints' ISM templates, re-assign any null `static_mesh` by name,
  recompile and save before rebuilding; otherwise generation fails or silently drops modules.
- **Stairs and floors.** A single run of 300 cm rise needs ~600 cm run and a hole of the same length.
  Give each flight a landing cell (at least one floor cell beyond its top) and never stack a flight
  directly above another: plan alternate stair strips separated by a floor cell, keep one-cell
  margins from walls at both ends of a strip, and put guard railings on the open edges only (never on
  the arrival edge). Confirm stairs geometrically (top step z equals the next level) and by navmesh
  path from outside to every floor, not only by projection at the stair mid-point.
- **Validate with real component bounds and expected-vs-actual matching.** Compare planned module
  transforms against live ISM world transforms (position tolerance, yaw), flag leftovers as
  mismatches, hash a name/GUID-independent world-transform digest, then run AABB rules on real mesh
  bounds: duplicates, ground contact (min z), building overlaps, door-aperture clearance (exclude the
  door module itself), stair counts, and material slots. Treat constructive overlaps (cornice bands,
  slabs around walls, roof overhangs) as allowed and document the rules.
- **Ground and lighting for captures.** A UV-mapped PBR material on a large scaled plane stretches
  into streaks; tile a modular ground cell (ISM grid with 0..1 UVs per cell) instead. Rough
  near-constant materials on horizontal planes read washed-out at grazing angles from a high camera
  because of sky reflection, not because of a wrong material parameter; judge lighting at street
  level. For editor captures hide PCG volumes, nav bounds and other wireframe actors with
  `set_is_temporarily_hidden_in_editor(True)` and restore them afterwards.

- **Hash numbers, not Unreal struct reprs.** `str(vector_struct)` embeds a transient Python address;
  a digest built from `str(actor_location)` changed between two calls on an unchanged scene. Format
  the numeric fields explicitly (rounded x/y/z, yaw, scale) and re-hash twice in the same session
  before trusting a digest.
- **Custom triangle buffers are a crash risk.** Building a pyramid with `append_buffers_to_mesh`
  crashed the UE 5.9 editor during a batch of Geometry Script asset creations (the save of the
  preceding asset survived; the editor had to be relaunched). Prefer `append_box` /
  `append_simple_extrude_polygon` compositions (for a hip roof a stepped stack of shrinking boxes
  with explicit collision is stable), create risky geometry alone, and re-read the asset registry and
  manifest after any crash before rebuilding what may already exist.
- **Long scripts with top-level `await`.** When an editor Python tool runs `exec`-ed scripts and the
  script awaits tool calls, wrap the body in an `async def _main():` (indent one level, keep `import`
  lines at the very top of the outer script) and place `call_tool`, `unreal`, `json`, `asyncio` in
  the exec globals; a plain `exec` rejects `await` and an inner `import` is refused by validators.
  Keep each call's runtime bounded and verify side effects from saved artefacts rather than assuming
  the dropped return value was a failure.

## Native PCG capability routing
Before extending a procedural generator, discover native PCG skills for graph authoring, shape grammar, runtime generation, debugging and performance. Choose editor generation versus runtime streaming according to the actual need; do not convert deterministic persistent generation into a runtime system without approval. Use the existing measured geometry/idempotence gates for both when applicable; validate runtime activation/cleanup separately in an owned session and use performance-profiling for cost. Treat native skill names and graph schema as version-dependent; never overwrite the existing evidence with community recipes.
