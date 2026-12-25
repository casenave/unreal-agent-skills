# Parametric spline enclosure and footprint clearance (T08.12f, UE 5.9 observed)

Use this recipe for a regenerable fence or wall enclosure around existing buildings while preserving an authored gate opening. It replaces hand-moved generated segments as a final solution.

## Declarative sources and parameters

- Keep the enclosure Blueprint, graph and assets owned. Expose native parameters: spline control points, panel asset list, building tag/class filter, clearance margin, gate opening and seed.
- In the observed project, direct point edits on the `SplineComponent` in the Blueprint SCS did not survive map reload. Carry points in an instance-editable `RoutePoints` array and rebuild the spline in `UserConstructionScript`; reload verified the point count and lengths (29/28 points, 10953.5/10983.3 cm). Verify your own persistence after save + reopen.
- Let the native graph compute placements and transforms; Python only orchestrates native calls and validation, never places final fence geometry.

## Native graph shape

`GetSplineData` → `Place_OnSpline` → panel footprint (from actual panel bounds) → building footprints expanded by clearance margin → `Difference` → `Spawn_Assets` with collision enabled (`BlockAll`).

- Derive building footprints from actual mesh-component world bounds/OBBs (transform all 8 bounds corners; include rotation/scale), filtered by the owned building tag/class, not by every actor of a class. Exclude hidden editor-only components such as PCG's `BillboardComponent`, which can inflate `get_actor_bounds()`.
- Keep the gate opening explicit in the source parameters or graph; verify its gap independently of building exclusion.
- Generated instances must stay owned by the component; do not hand-edit or move generated segments to pass acceptance.

## Cache and ground placement traps observed

- `GetSplineData` returned stale geometry after in-place point edits. Recreate or re-tag the owning actors, or force a fresh requery/generation, then verify actual output instead of patching stale instances.
- A PCG `World Raycast` after `Place_OnSpline` hit the old fence meshes being replaced and reset panel rotations. Do not cast against obsolete or generated colliders. Author the spline at ground elevation using filtered traces (explicit channels/ignored actors, excluding the replaced fence) or verified ground projection, or remove the world raycast when it causes stale hits.

## Regeneration and clearance validation

1. Save and reopen the map; verify persisted control points/lengths, owning graph, parameters and dirty state.
2. Reuse `validation_toolkit.audit_instance_overlaps` from `pcg-validation-optimization`: pass generated fence AABB records and building AABB records with the configured `clearance_cm`. Broad-phase positives need narrow-phase or intended-contact review. Assert zero intersections, record minimum clearance, and separately verify every intended building is inside the enclosure and the gate gap is open. AABBs are conservative screening, not proof for concave geometry.
3. Reuse `validate_pcg_seeds` or the existing idempotence loop: cleanup → confirm zero residual generated actors → generate → wait idle, repeat with the same seed and compare stable counts, transforms, materials, collision and digest. Then reload and rerun the checks and a cleanup/generate cycle.
4. Verify generated instances have the intended collision, then run real navigation/traversal tests for the preserved gate opening (see `navmesh-verification` and `gameplay-testing`). Save only owned validated packages.

Observed T08.12f result: 32 manual fence actors were removed; the regenerable enclosure produced 72 ISM instances with `BlockAll`, 18/18 houses inside, 0 fence/building intersections, 159.2 cm minimum AABB clearance and the gate opening preserved. These are session observations, not universal values. No new executable helper was required for this check.
