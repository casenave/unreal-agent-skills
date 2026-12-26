# Reusable validation toolbox (UE 5.9)

Use the reviewed, dependency-free `scripts/validation_toolkit.py` from the pcg-validation-optimization skill root. Shipped with the existing physical skill tree; no new plugin, infrastructure or project assets. An optional orchestration/measurement library, not a generator. No actions run on import.

## Access and invoke

Resolve the actual skill-root file through the installed capability, authorized host read, or canonical repository at the skill revision. Do not assume the client and editor share a filesystem. Read the script before execution, and verify live Python symbols and native schemas. For MCP, concatenate the reviewed script source and a short scope/assertion + invocation script into one editor Python execution; the final expression is the compact result. Alternatively import from the verified host path (disable bytecode writing to deployed skills). Never download/execute arbitrary remote code inside the editor or alter the deployed skills tree. Use small chunks and yield between them; synchronous spatial functions are intended for bounded batches, not millions of queries on the game thread.

All distances in cm and coordinates in world space. Reports have status, counts and bounded failure examples. Exceptions, unsupported bindings, empty expected sample sets or interrupted checks are not PASS. For a required empty output, check expected zero explicitly outside the toolbox. Record input revision, probe domain and tolerances. No implicit world selection, save, cleanup, graph execution or PIE start/stop.

| Function | Inputs / result | Scope |
|---|---|---|
| audit_mesh_collision | XY probes, independent geometry-hit and physical-hit callbacks returning (surface ID, world Z) or None | Finds missing/wrong-height/wrong-owner hits |
| audit_terrain_seams | (x,y,normal axis) triplets, trace callback | Three traces per seam point |
| audit_instance_support | (instance ID, expected world contact XYZ), trace callback | Support height, not pivot unless pivot is contact |
| audit_instance_overlaps | world AABB records, optional second set/clearance | Conservative sweep broad phase |
| validate_pcg_seeds | snapshot/apply/generate/check/restore/check_restored callbacks | Serial regeneration with restoration attempt in finally |
| test_pie_traversal | live position, grounded, movement and target callbacks | Actual tick movement in owned PIE, not key binding acceptance |
| save_validated_assets | reports + world/PIE/dirty/save callbacks, exact package allowlist, confirm | Explicit targeted save gate |

The two UE adapters below and audit_mesh_collision were smoke tested together on a translated DynamicMeshActor: 121/121 comparisons within 1 cm. The packaged seam helper passed 788 triplets (2,364 traces, 40 cm threshold) and instance support helper passed 3,475 pivot-contact probes (5 cm threshold). These terrain-only checks explicitly ignored the identified peripheral vegetation owner; no dirty packages. Other packaged functions are offline-tested, not yet live Unreal-tested; the earlier workflow was observed independently.

## Geometry and physical collision

Establish intended world and actor/component ownership first. Example (caller resolves variables, not project defaults):

```python
# Verify actor AND component transform is translation only (unit scale,
# identity rotation); otherwise provide a properly transformed callback.
geometry = make_unreal_mesh_bvh(
    unreal, mesh, origin_xyz=mesh_world_origin,
    surface_id=expected_collision_actor.get_path_name(), top_z=trace_top)
physics = make_unreal_vertical_trace(
    unreal, world, top_z=trace_top, bottom_z=trace_bottom,
    object_types=[unreal.ObjectTypeQuery.ECC_WORLD_STATIC,
                  unreal.ObjectTypeQuery.ECC_WORLD_DYNAMIC])
report = audit_mesh_collision(probes_xy, geometry, physics, tolerance_cm=1)
report
```

Discover ObjectTypeQuery values and HitResult tuple fields in current engine; actor path must identify intended collider (which may be separate proxy). Include relevant object types; don't filter away unknown blockers. A terrain-only support test after diagnosing blocking objects may explicitly ignore identified decoration or audited actor; record ignores, and separately test actual Pawn-channel collision/sweeps. First blocking hit ID/height and start penetration matter. Use geometry-derived probes both inside tiles and near bridge/road junctions, sample edges independently, capture Lit plus Player Collision. Render-hidden collision proxies may be absent from visualization: physical traces decide. Rebuild BVH after geometry edits. Do not assume rendered shape, collision cook and pawn collision agree.

Example seam report: `audit_terrain_seams([(x, y, "x"), ...], terrain_trace, max_step_cm=40, offset_cm=5)`. Tolerances depend on walkable slope, step height, capsule and intended geometry. Check all neighboring tile edges, corners and transitions. Do not mistake steep intentional banks for walkable seams.

For instances, derive actual world AABBs from mesh local bounds transformed by each instance/actor transform (all 8 corners for rotation/scale). Use `audit_instance_overlaps(buildings, roads_or_props, clearance_cm=50)`; broad-phase positives need narrow-phase review and intended-contact classification. Test canopy, door/entrance and swept pawn constraints separately. If pair/sample budget exceeded, split coherently including cross-boundary pairs; don't omit failed samples.

Observed T08.12f reused this same `audit_instance_overlaps` primitive for a parametric enclosure: generated fence AABBs versus actual building mesh-component AABBs (not actor bounds, which include hidden PCG billboard components) with the configured clearance found 0 intersections and 159.2 cm minimum clearance; house-inside and gate-opening checks remained separate assertions. Across T08.12e/f the existing primitives covered overlap screening, PCG seed/idempotence runs, PIE traversal and scoped saves; no new executable helper or Python geometry replacement was demonstrated as missing.

## Batching real calls (T08.12e/f observed)

Layers: **external call** = client tool part (`execute`, `shell`, `read`); **MCP call** = one Unreal MCP invocation (`execute_python`, `call_tool`); **native operation** = verified Unreal binding/internal call inside editor Python. In T08.12e/f, 82/102 and 218/225 outer `execute` parts carried one Unreal MCP call (69/149 `execute_python`), and metadata showed 122/230 nested Unreal MCP calls and 6/13 explicit nested errors. Outer calls measured transport, not work; repeated compressible sequences were independent read/assertion rounds, not missing primitives.

Batch independent operations with existing primitives (resolve live symbols first; invocation shape, not a new helper):

```python
report = audit_instance_overlaps(fence_boxes, building_boxes, clearance_cm=clearance)
result = {"instances": len(fence_boxes), "overlap": report,
          "houses_inside": inside_count, "gate_open": gate_check}
result  # counts + bounded examples, not all records
```

- **Geometry/scene:** collect owned bounds/transforms/digests then call relevant `audit_*` in the same batch; return counts and bounded failures.
- **PCG:** call `validate_pcg_seeds` or one bounded idempotence loop with native callbacks; return its report and one marker.
- **Interaction states:** keep input/frame steps sequential (baseline → input/frame → post-state); merge quest, widget, save hash/bytes and dirty-set readbacks in the post-state batch.
Return digests/bounded examples and a local diagnostics path; count verified native ops with `ExecutionMetrics` separately from MCP/external calls.

## Repeatable PCG generation

Read graph ownership, regeneration and native parameters. Use existing native PCG tools: inspect GetGraphInstanceParams/GetGraphSchema, then SetGraphInstanceParams, ExecuteGraphInstance (await completion and inspect diagnostics), ResetGraphInstanceParams only if it restores exact original overrides. Snapshot override presence as well as value; a default and a same-valued explicit override are not equivalent. Supply caller-owned async callbacks using discovered signatures. Do not pass mutable references as snapshot.

```python
result = await validate_pcg_seeds(
    seeds, snapshot=read_owned_instance_overrides,
    apply_seed=set_owned_seed, generate=generate_and_check_diagnostics,
    check=check_world_invariants, restore=restore_overrides_and_regenerate,
    check_restored=validate_baseline_again)
result
```

Check callbacks return nonempty reports. Same-seed idempotence remains a separate required test: compare actual counts, sorted stable transforms, ownership and absence of stale duplicates; report tolerances. For seed matrices record min/max counts, failures and explicit coverage; one seed passing full gameplay does not imply all seeds passed gameplay. Keep each callback bounded, yield between operations, split long runs into owned chunks. A finally block attempts restoration on failure; after timeout, disconnect or restore failure, inspect live state before retrying or saving. Verify original graph/overrides and regenerated baseline. Don't save temporary seeds.

## Real movement

Read gameplay-testing's session/input reference. Verify no preexisting user PIE; acquire exact owned PIE world/pawn, spawn and actual character movement component. Verify input mappings separately (including layout). In UE 5.9, the live PIE world path from ListWorlds could be resolved with `unreal.find_object(None, exact_pie_world_path)` when generic world access returned None. Don't reuse stale PIE paths; verify player pawn belongs to that world. Example for known clear route in a session you started:

```python
def position():
    loc = pawn.get_actor_location()
    return (loc.x, loc.y, loc.z)

def move(dx, dy):
    pawn.add_movement_input(unreal.Vector(dx, dy, 0), 1, True)

result = await test_pie_traversal(
    position=position, grounded=movement.is_moving_on_ground,
    move=move, destination=target_xy, timeout_s=25)
result
```

Use one waypoint/segment per call; reverse each critical crossing. Read actual capsule dimensions and sweep routes first. Capture actual player-view state. Per-tick `await asyncio.sleep(0)` allowed movement to reach target in earlier UE 5.9 tests, while sleeping a fixed 0.016 s between inputs did not reliably move pawn. Tests movement behavior, not Enhanced Input mappings. Start/end only your own PIE; don't teleport for traversal acceptance. Ground checks fail on falling; use different instrumentation for intentional jumps.

## PCG volume integration in an owned level (C09R observed, UE 5.9)

Discover the live `PCGComponent`/`PCGEditorSubsystem` contracts first. In a saved level, assign the graph with `PCGComponent.set_graph(graph_asset)` (direct `graph` property assignment was protected/failed), execute with `PCGEditorSubsystem.execute_graph_instance` (or the verified component generate API), yield until completion, then inspect generated `InstancedStaticMeshComponent` layers and instance counts in the level world. A C09R reload check found 4 ISM layers / 217 instances persisted, with corridor `|y| <= 400` and radius-500 exclusion disks around start/place/relic satisfied; verify those invariants from actual transforms, not registry or tool status. Save only the owned map/helper packages with targeted saves, reload the map, and confirm the map's transitive AssetRegistry dependencies reach the PCG graph and meshes. Do not substitute Python-spawned instances for PCG output.

## Targeted persistence

Save gate requires explicit caller confirmation, PASS reports, current world match, no active PIE and exact authorized dirty package allowlist. Resolve actual dirty map/content packages from EditorLoadingAndSavingUtils; callback should save a named asset or verified current level only (not SaveAll), check return status and re-read dirty sets. Use immutable expected world/allowlist from preflight, not a new allowlist built from dirty packages after the test. Refuse unrelated dirty assets. Reports must apply to current graph/map state; run required visual and gameplay checks, not just synthetic PASS. A save is not transactional across packages: on partial failure inspect the saved subset, retain evidence, do not roll back unrelated packages. Reopen when authorized and repeat critical checks.

## PCG material usage and packaging readiness (T08.11, UE 5.9)

Observed Map Check warning: `Material was missing the usage flag InstancedStaticMeshes. If the material asset is not re-saved, it may not render correctly when run outside the editor.` Map Check or editor rendering can automatically enable the usage flag in memory and dirty a shared material package without an explicit authoring operation. An in-memory True flag does not establish that the flag is persisted on disk.

Before packaging, inspect relevant ISM/HISM material usage requirements, verify persisted usage flags, check material compilation and Map Check warnings, and validate actual packaged rendering when available. Correct shared-material cases only through owned material/graph duplicates and native PCG regeneration as described in pcg-graph-composition's graph ownership contract; never modify protected shared assets without authorization or treat manual generated-ISM patching as the persistent fix.

The save gate above assumes the authorized dirty set is exactly the packages to save (it refuses any other dirty package and requires none remaining). When legitimate pre-existing shared dirty packages must remain, do not clear their flags to satisfy it: verify owned package saves against baseline dirty sets and disk hashes, and report preserved dirty packages. Record baseline dirty packages and disk hashes before inspection or mutation because Map Check and package reload can dirty referenced assets/maps; rely on persisted hashes and reloaded state, not only in-memory dirty flags.

## Test status

From repo root: `python -B -m unittest discover -s evals -p 'test_*.py'`.
No Unreal requirement; fakes exercise failures, restoration, bounded behavior, and save refusal. They do not prove editor APIs work across versions. The live smoke tests used only read-only BVH and trace operations (121 geometry/physics probes, 788 seam triplets, 3,475 instance-contact probes; no dirty assets), no regeneration, PIE or save. See evals/tasks/pcg-toolkit-01.md for authorized scratch-level behavioral test.
