# Authoring modular architectural kit meshes in-engine with Geometry Script (UE 5.9)

Use when no suitable kit exists in the project or catalog: build modular StaticMesh assets (wall, window, door, corner, slab, railing, stair, roof slope, gable, chimney...) from boxes and extruded polygons, with real apertures, explicit collision and materials reused from the project.

## Class names (UE 5.9)

`GeometryScriptLibrary_*` does not exist here. The callable classes are:

- `GeometryScript_Primitives`: `append_box`, `append_box_with_collision`, `append_rectangle_xy`, `append_simple_extrude_polygon`, `append_linear_stairs`, ...
- `GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh`
- `GeometryScript_MeshEdits` (`append_buffers_to_mesh`, ...), `GeometryScript_MeshTransforms` (`rotate_mesh`, `translate_mesh`, ...), `GeometryScript_MeshQueries`, `GeometryScript_MeshSelection`
- `GeometryScript_Collision`: `combine_simple_collision_array`, `set_simple_collision_of_static_mesh`, `generate_collision_from_mesh`, `reset_simple_collision`
- `GeometryScript_UVs`, `GeometryScript_Materials`, `GeometryScript_Normals`

List `dir(unreal)` for names ending in `_Primitives` etc. before assuming the older library names.

## Creating one asset

```python
po = unreal.GeometryScriptPrimitiveOptions(); po.material_id = 0   # material id = section index
BASE = unreal.GeometryScriptPrimitiveOriginMode.BASE
vis  = unreal.DynamicMesh()
col  = unreal.DynamicMesh(); colls = []
# BASE origin: X/Y centred on the transform, Z starts at the transform -> pass location z = centre - height/2
unreal.GeometryScript_Primitives.append_box(vis, po, unreal.Transform(location=(cx, cy, cz - sz/2)),
                                            sx, sy, sz, 0, 0, 0, BASE, None)
r = unreal.GeometryScript_Primitives.append_box_with_collision(col, po, unreal.Transform(location=(cx, cy, cz - sz/2)),
                                                               sx, sy, sz, 0, 0, 0, BASE, None)
colls.append(r[1] if isinstance(r, tuple) else r.simple_collision)
opts = unreal.GeometryScriptCreateNewStaticMeshAssetOptions()
opts.enable_recompute_normals = True; opts.enable_recompute_tangents = True; opts.enable_collision = False
sm, outcome = unreal.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(vis, path, opts, None)
sc = unreal.GeometryScript_Collision.combine_simple_collision_array(colls, None)
unreal.GeometryScript_Collision.set_simple_collision_of_static_mesh(
    sc, sm, unreal.GeometryScriptSetSimpleCollisionOptions(),
    unreal.GeometryScriptSetStaticMeshCollisionOptions(mark_as_customized=True), None)
smats = []
for mi in mats:
    m = unreal.StaticMaterial(); m.set_editor_property('material_interface', mi)
    m.set_editor_property('material_slot_name', mi.get_name()); smats.append(m)
sm.set_editor_property('static_materials', smats)
unreal.EditorAssetLibrary.save_asset(path, False)
```

Pitfalls that cost time:

- `append_box` takes the three dimensions positionally; keyword names `dx/dy/dz` are rejected (`'dx' is an invalid keyword argument`).
- `enable_collision=True` on the create options does NOT create simple collision (BodySetup `agg_geom` comes back empty). Always set collision explicitly as above. The collision boxes live in a separate DynamicMesh that is never turned into an asset.
- Build the collision from deliberate pieces, not one box per mesh: a wall with a door opening needs left pier + right pier + lintel boxes so the doorway stays passable; a window wall can be a single solid box. Decorative protrusions under ~15 cm need no collision.
- For convex shapes (gable prism, hip/pyramid roof) build the visual mesh, then `generate_collision_from_mesh(vis, options_with_method_CONVEX_HULLS)` and apply with `set_simple_collision_of_static_mesh`.
- `unreal.StaticMaterial(...)` rejects constructor kwargs such as `imported_material_slot_name`; create it and use `set_editor_property`.
- Prism with an apex: build with `append_simple_extrude_polygon` in the XY plane, then `GeometryScript_MeshTransforms.rotate_mesh(mesh, unreal.Rotator(roll=90.0), unreal.Vector(0,0,0), None)` (polygon Y -> Z) and `translate_mesh` to centre the extrusion. `Rotator` keyword args are unambiguous (positional order is roll, pitch, yaw).
- Reuse project material instances that use world-aligned mapping parameters (e.g. a parent material with `WA_*Tex` + `TexSize`): procedural box UVs then do not matter. Creating a tiny constant-colour material for glass (base colour, roughness, metallic constants) is a few `MaterialEditingLibrary` calls.
- Record a manifest (bounds origin/extent, material list, collision kind, triangle count) and read `sm.get_bounds()` plus `body_setup` back after creation; a returned mesh object is not proof of correct bounds or collision.

## Script placement on a remote editor

The editor often runs on another Windows host than the agent shell. Local agent paths are invisible to it. Write scripts to the project with `FileSystemToolset.WriteTextFile` (`<Project>/Saved/<phase>/build_kit.py`), run them with `exec(compile(open(path, encoding='utf-8').read(), path, 'exec'), ns)` inside `execute_python`, and patch long scripts on the host with `FileSystemToolset.EditTextByAnchor` instead of resending the whole file.

## Batch size

Creating dozens of assets with collision in one `execute_python` call blocks the editor game thread long enough for the MCP transport to time out (SSE stream ended, then session parked) and loses the call's result. Create a few assets per call, write the manifest incrementally to disk, and re-read reality (Asset Registry, manifest) after any dropped call before repeating work that may already have happened.

## Kit conventions to decide before authoring

Grid unit (e.g. 300 cm), wall thickness (e.g. 20 cm), floor slab thickness and where the finished floor top sits relative to wall bases, module local frame (X along the wall, -Y outward, Z up, pivot at base centre), and which modules carry collision. Keep these as explicit constants shared by the kit generator, the planner and the validator.
