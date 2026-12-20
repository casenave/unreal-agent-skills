# Modular building generators: ISM, validation and multi-storey interiors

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

