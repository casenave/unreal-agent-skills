# NavMesh verification

Concrete checks for distinguishing a navigation volume from working navigation
coverage. Values are UE 5.9 measurements from a 300×300 m village validation
level; adapt coordinates and agent margins to the scene.

## 1. Read the navmesh data, not only the bounds volume

- `NavMeshBoundsVolume` gives intended build volume; it is not coverage.
- Query the navigation data summary (for example `NavMeshToolset.DescribeNavMesh`
  with `bIncludeNonDefaultProperties=true`, or the RecastNavMesh asset):
  `tileCount`, `activeTileCount`, `navmeshBounds`, `runtimeGeneration`,
  `bDrawingEnabled`.
- UE 5.9 example: `tileCount=2883`, `activeTileCount=1083`, bounds
  `[-15808, 15808]` XY (the actual navmesh bounds can extend past the volume's
  ±15000), `runtimeGeneration=Static`, tile size 988, agent radius 35, height 144.
- An abnormally small bounds/tile count (for example 20 m around the origin with
  3 tiles on a 300 m map) means Recast only had that geometry: verify ground and
  obstacle collision contribution, `CanEverAffectNavigation`, nav build settings,
  and rebuild navigation after geometry changes; then re-read the summary.

## 2. Coverage sampling

1. Sample a regular ground grid with a bounded pitch (5 m full pass or 10 m spot
   pass).
2. Exclude points inside real obstacle footprints (build footprints from actual
   mesh-component AABBs or OBBs plus an agent-radius margin). Do not use actor
   bounds blindly: PCG-generated actors may carry a hidden editor BillboardComponent
   that inflates `get_actor_bounds()`.
3. Project each remaining free point with bounded horizontal/vertical extents
   (for example horizontal 60 cm, vertical 200 cm at z=50).
4. Acceptance: ≥95% projected (UE 5.9 achieved 3211/3211 = 100% full pass and
   808/808 = 100% spot pass), and report projected Z/fail coordinates.
5. Bounding boxes alone are not coverage evidence, and neither is a tile counter.

## 3. Complete path checks

- Run `FindPath` with partial paths disabled (`bAllowPartialPath=false`) from the
  player start to distant terrain corners and intermediate targets.
- UE 5.9 examples from (-10000, 0, 120): (14000, 14000, 50) → Success, 27899.3 cm;
  (-14000, -14000, 50) → 14649.5 cm; (14000, -14000, 50) → 28166.8 cm;
  (-14000, 14000, 50) → 14649.5 cm.
- A Fail whose start lies inside a building or off-mesh is a bad sample, not a
  navmesh hole. A reachable start and a complete path are functional evidence.

## 4. PIE worlds and diagnostic counters

- PIE refs accepted by `NavMeshToolset`: `world.refPath` =
  `/Game/<dir>/UEDPIE_0_<Map>.<Map>`, `navData.refPath` = the same root +
  `:PersistentLevel.RecastNavMesh-Default`, `agentName=""`.
- In UE 5.9 PIE reported `activeTileCount=0` while `tileCount=2883`,
  `ProjectPointToNavMesh` succeeded, and `FindPath` returned the same 27899.3 cm
  path as the editor world. Judge navigation by projection and path results, never
  by `activeTileCount` alone; report the counter anomaly as an observation.
- After geometry changes (Blueprint rebuild, PCG regeneration), re-read the
  navmesh summary and rerun at least one far path; confirm bounds, tile counts and
  path lengths match expectations or rebuild navigation.

## 5. Rebuild capability and Python-created/resized bounds (UE 5.9)

- `NavMeshToolset` in the UE 5.9 MCP registry exposed queries only (FindPath,
  ProjectPointToNavMesh, DescribeNavMesh, GetTileInfo, RaycastNavMesh, bounds/area/info
  readers) - no build or rebuild tool, and console-command search for nav/recast/path
  returned no entries in the 2026-12-20 inspection. For geometry changes (e.g. cutting a
  door opening into a wall) not covered by the bounds call below, no remote rebuild was
  established: record it as BLOCKED and ask the user to run Build > Build Paths in the
  editor; until then mark traversal through the new opening NOT TESTED, not failed.
  Rerun the section 3 path checks after the manual rebuild.
- **Bounds volume created/resized from Python (verified T08.9):** after spawning or
  scaling a `NavMeshBoundsVolume` in editor Python, tiles did not build until
  `unreal.NavigationSystemV1.get_navigation_system(world).on_navigation_bounds_updated(volume)`
  was called. Before the call, `DescribeNavMesh` showed invalid `navmeshBounds` and
  `ProjectPointToNavMesh` returned false. After the call, projection succeeded, bounds
  became valid and tiles built (468 total, 192 active in that session). Verify in order:
  `DescribeNavMesh` bounds/tiles, `ProjectPointToNavMesh` samples, complete `FindPath`,
  runtime PIE projection/movement, then save the map and verify projection and paths after
  level reload. Do not assume this call rebuilds arbitrary changed geometry beyond bounds
  updates without a fresh check.
- `FindPath`'s input schema requires `areaCostOverrides`, `excludedAreaClasses` and
  `navData`; pass empty arrays for the first two and a navigation-data reference for
  `navData`. `ListNavData` is the candidate source but its response may need defensive
  parsing (JSON string vs object).

## 6. Dynamic gate navigation validation (T08.12e/f, UE 5.9 observed)

- Inspect the nav data's `runtimeGeneration` and verify `Dynamic` persists after save and map reload when a gate must change connectivity at runtime. Changing collision/opening state alone does not prove the navmesh updated.
- Test closed then open with `FindPath` (partial paths disabled) from both sides plus actual player/AI movement; in the observed village, closed paths failed and the pawn stopped at the gate, while a real lever `E` opened the doors and paths succeeded both ways with AI traversing outside and returning. Re-closing restored failed paths. Test before and after reload.
- Treat a NavLink or any bypass as a separately designed native solution requiring its own validation; do not add it merely to make a path query pass. Record PASS/FAIL/BLOCKED and exact path/motion evidence.
