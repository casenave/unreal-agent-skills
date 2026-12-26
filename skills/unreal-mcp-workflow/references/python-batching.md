# Editor Python and batching (UE 5.9)

## Verified local method (December 2026)

The native PythonScriptingTools toolset has read_me and symbol lookup; discover its real qualified name. Its execute_python accepts Python code, evaluates the final expression, supports top-level await and a fully qualified internal await call_tool(name, **arguments). Imports belong at the top; print goes to editor logs rather than the result. Recheck all current contracts. Use native Python to aggregate data and internal tool calls; return JSON-compatible summaries; yield cooperatively in long loops. Do not block the game thread with sleep, networking or process calls. For large batches, write a script to an authorized project-side location only if necessary, inspect it and its side effects, and use short bounded execution slices.

Observed on the 19 December 2026 UE 5.9 test setup: 20 individual lightweight calls took 31.193s; 1,000 internal ListWorlds calls took 3.945s motor time and 6.061s total; a mixed read of 344 internal calls took 2.832s total. These are isolated lightweight measurements, not guarantees for import, compile, render, or mutation. Python 60s and 90s succeeded; 120s failed with uncertain engine completion. Aim at most 60s per invocation and split expensive work with margin. No universal ceiling is asserted. Start captures at 640x360 or 1024x576. See visual-review for actual image transport.

## Mutation visibility: readback is not proof of render (verified 2026-12-20, UE 5.9)
Observed while polishing a generated site: toolset parameter writes (SetVectorParameter /
SetScalarParameter on MaterialInstances, intensity/exposure writes on existing light actors)
persisted and read back correctly from the asset, yet repeated viewport captures showed the OLD
appearance. In-place edits of struct lists returned from get_editor_property (e.g.
vector_parameter_values entries) are silent no-ops. What DID refresh the render: asset-level
changes (new/reimported textures, new MaterialInstances, mesh slot reassignment via
StaticMesh.set_material) and destroy+respawn of actors (lights, volumes). Practical rule: after a
visual mutation, verify with a fresh capture; if unchanged, prefer respawn/new-asset over repeated
property writes, and never conclude a fault from readback alone.

## Spawned lights, rebuilt meshes and PCG spawners (verified 2026-12-20, UE 5.9)
Three traps hit while polishing a generated industrial site; all reproduced and fixed:
1. **Spawned light mobility**: `spawn_actor_from_class(DirectionalLight/SkyLight)` yields
   STATIONARY mobility. Without a lightmap build the editor renders such lights as contributing
   nothing (scene reads black while sky/emissive still show). Set `mobility` to
   `unreal.ComponentMobility.MOVABLE` (enum members are UPPERCASE) at spawn, before first capture.
2. **Reimport resets material slots**: re-running an OBJ→StaticMesh import over an existing asset
   resets its material slots to the import mapping (often placeholder instances whose albedo maps
   are preview spheres = near-black render). After any parametric rebuild, reassign instances per
   mesh (slot or whole-mesh `set_material`) and save before judging visuals.
3. **Direct mesh-selector property may be protected**: in the earlier UE 5.9 test, Static Mesh Spawner selector entries exposed Mesh as protected; direct assignment failed. This was not a limitation of graph-driven scatter as a whole. A later UE 5.9 session successfully used native AddSubgraphNode with the installed Spawn_Assets primitive, its asset-array parameters, collision and graph connections to generate instanced vegetation. Prefer that native route; discover actual subgraph schema and wire its parameters. Do not silently substitute Python scatter. Historical seeded ISM/HISM fallback and imported-mesh collision did not carve Recast in the earlier test; verify real nav reachability on the intended fixture.

## Reusable script toolbox

Before writing a repetitive audit from scratch, discover reviewed scripts within the relevant installed skill. The pcg-validation-optimization skill ships validation_toolkit.py for collision/BVH, AABB, seams, support, multi-seed checks, PIE movement and scoped saves; performance-profiling ships a frame-time summarizer. Read source and its evidence status, use the correct host and scope, and verify live bindings. Scripts are optional, dependency-free orchestration components: concatenate a reviewed script and bounded invocation for editor MCP or load it from its verified editor-host path without writing to deployed skills. Do not import unknown network code or turn native procedural generation into Python placement. Unit-test reusable logic offline and keep engine-dependent integration tests on authorized fixtures.

## Editor Python API traps (verified 2026-12-21, UE 5.9)

Observed while neutralizing masked placeholder actors and tuning lighting in a village level; all
reproduced with readbacks:
1. **Visibility persistence**: editor eye-visibility (`is_hidden_ed`, native `SetActorHidden`) is
   transient per editor session and is NOT serialized. The actor property `hidden` ("Hidden in
   Game") IS serialized. A placeholder that must stay invisible across editor restarts needs both;
   after a restart only re-apply editor visibility (game-hidden and collision survive).
2. **Collision setter takes an enum, not a bool**: `PrimitiveComponent.set_collision_enabled()`
   expects `unreal.CollisionEnabled.NO_COLLISION` (ByteProperty). Passing a Python bool raises a
   NativizeProperty TypeError, which broad `try/except` hides and reads as a silent no-op. Collision
   fields are not exposed as editor properties. For guaranteed non-collision also call
   `set_collision_profile_name("NoCollision")` (serialized; all channels Ignore). Note
   `get_collision_enabled()` can still read back the old type after the enum write, so verify with
   the profile and an actual trace/PIE probe, not that readback alone.
3. **Light color**: use `set_light_color(unreal.LinearColor(...))`; `set_editor_property("light_color", ...)`
   fails with a Color/LinearColor conversion error. LinearColor alpha is not a light attribute here;
   set a=1 to stay in the valid range.
4. **Rotation signature**: `Actor.set_actor_rotation(rotator, teleport_physics)` requires the second
   positional argument in editor Python.
5. **Gizmos leak into captures**: editor gizmos (e.g. the PlayerStart sprite) appear in
   `CaptureEditorViewport` output even with `bShowUI=False`. Hide the gizmo owner for clean
   reference captures and restore it afterwards; the icon is cosmetic and never ships in game.
6. **Newly authored assets and registry persistence (verified T08.8, UE 5.9)**: after creating or
   duplicating assets, `AssetRegistryHelpers.get_asset_registry().get_assets_by_path()` /
   `EditorAssetLibrary.list_assets()` did not enumerate them until explicit saves; `save_asset`
   over that incomplete list saved only the map and left dirty content packages. Track the exact
   owned package paths, call `EditorAssetLibrary.save_loaded_asset`/`save_asset` per path, verify
   the owned saved packages are no longer dirty and files exist on disk, then reload and verify
   persisted properties. Preserve and report legitimate pre-existing dirty shared packages
   instead of requiring globally empty dirty sets or blindly clearing their flags; Map Check
   and package reload can themselves dirty referenced assets/maps. Do not declare an asset
   falsely absent from the registry before saving it.
7. **Save-slot probe and Blueprint DSL vs Python names (T08.12e)**: `GameplayStatics.does_save_game_exist(slot_name, user_index)`
   required the second `user_index` argument in UE 5.9 Python (e.g. `0`). A class valid in
   Blueprint DSL (for example `KismetSystemLibrary.K2_SetTimer`) is not necessarily exposed as
   `unreal.KismetSystemLibrary`; discover live Python symbols/arguments with `search_symbols`/`get_symbol`
   and the native node schema separately.

## Mandatory batching policy (proposed regression guard)

Batch >5 actors/components by default (policy, not engine limit); group smaller repeats when practical. Prefer reflected Python for reads; use internal await call_tool for native write validation/semantics unless direct Python equivalence is verified. Never bypass permissions. Document exceptions, bound batches, return compact summaries. For recurring discovery/helpers read [compact tool workflow](compact-tool-workflow.md) when needed.

Example: diagnose an occluded landmark by collecting camera pose, bounds and candidate occluders in one batch, then test a few hypotheses with actual captures. Snapshot temporary visibility and restore in finally; if capture requires a separate call, retain a recovery snapshot until restoration is verified. Bounds are screening evidence, not proof of pixel visibility. Never toggle each actor via external calls when batching is available.

Track external calls, internal operations and captures separately if exposed; otherwise mark unavailable. Aggregate harness counters do not establish external MCP overhead. Preserve artistic feedback. This threshold is proposed, not newly benchmarked.

## Pattern (conceptual; confirm schema)

- Inspect current world and query actor inventory through the editor actor subsystem.
- Return count, class histogram and a bounded list of outliers instead of serializing every actor.
- If additional native calls are needed, await them by fully qualified name, collect per-item success/failure, and return a small result.
- For changes, compute a dry plan, recheck preconditions, apply scoped mutations, verify readback. Save only explicitly intended packages; do not assume return value proves a mutation.

Official contract: https://dev.epicgames.com/documentation/unreal-engine/using-python-with-ai-agents-in-unreal-engine?application_version=5.9 . The live schema takes precedence over examples. No new runtime tests were run for this migration.
