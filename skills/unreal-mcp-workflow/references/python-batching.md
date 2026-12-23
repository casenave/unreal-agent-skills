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
3. **PCG spawner is not Python-configurable**: `PCGToolset` CreateGraph/AddNode/ConnectNodePins/
   SpawnGraphInstance/ExecuteGraphInstance work, but Static Mesh Spawner's mesh selector entries
   expose `Mesh` as protected (set raises "protected and cannot be set"). Graph-driven mesh scatter
   therefore cannot be completed from Python; fall back to seeded ISM/HISM scatter with exclusion
   zones and document the blocker. Also verify nav by `find_path_to_location_synchronously` with an
   engine-cube control: imported-mesh fallback collision does not carve Recast, so straight paths
   across buildings are expected, not a nav failure.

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
6. **Water spline height is not actor height**: in a UE 5.9 WaterBodyRiver, an actor root at Z=44
   still returned endpoint surface heights above 90 cm when spline points had local Z offsets and
   their arrive/leave tangents had nonzero Z. For a required flat surface, inspect
   `WaterBodyComponent.get_water_surface_info_at_location` at endpoints and interior locations, not
   the actor transform alone. In the verified correction, preserving every point's X/Y while setting
   local point Z and both tangent Z components to zero, then calling `update_spline`, returned Z=44
   at those samples and retained river width/depth. Keep `fixed_water_depth` distinct from geometric
   river depth. This component readback is not proof that generated WaterMesh tiles refreshed; take
   a fresh real viewport capture. In one project session `on_water_body_changed(False, False, True)`
   also reverted spline state, so snapshot and re-read water state rather than calling it blindly;
   that side effect is not established as universal behavior.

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
