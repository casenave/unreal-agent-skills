# Parametric spline enclosure and footprint clearance (T08.12f, UE 5.9 observed)

Use for a regenerable fence/wall enclosure around existing buildings that preserves an authored gate opening. It replaces hand-moved generated segments as a final solution.

## Declarative sources and parameters

- Keep the enclosure Blueprint, graph and assets owned. Expose native parameters: spline control points, panel asset list, building tag/class filter, clearance margin, gate opening and seed.
- In the observed project, direct point edits on the `SplineComponent` in the Blueprint SCS did not survive map reload. Carry points in an instance-editable `RoutePoints` array and rebuild the spline in `UserConstructionScript`; reload verified point count and lengths (29/28 points, 10953.5/10983.3 cm). Verify persistence after save + reopen.
- Let the native graph compute placements/transforms; Python only orchestrates native calls and validation, never places final fence geometry.

## Native graph and observed traps

`GetSplineData` → `Place_OnSpline` → panel footprint (from actual panel bounds) → building footprints expanded by clearance margin → `Difference` → `Spawn_Assets` with collision enabled (`BlockAll`).

- Derive building footprints from actual mesh-component world bounds/OBBs (transform all 8 bounds corners; include rotation/scale), filtered by the owned building tag/class, not every actor of a class. Exclude hidden editor-only components such as PCG's `BillboardComponent`, which can inflate actor bounds.
- Keep the gate opening explicit in source parameters or graph; verify its gap independently of building exclusion. Do not hand-edit or move generated segments to pass acceptance.
- `GetSplineData` returned stale geometry after in-place point edits. Recreate/re-tag owning actors or force fresh requery/generation, then verify actual output instead of patching stale instances.
- A PCG `World Raycast` after `Place_OnSpline` hit old fence meshes being replaced and reset panel rotations. Do not cast against obsolete/generated colliders; author the spline at ground elevation using filtered traces (explicit channels/ignored actors, excluding the replaced fence) or verified ground projection, or remove the raycast when it causes stale hits.

## Regeneration and clearance validation

1. Save and reopen the map; verify persisted control points/lengths, owning graph, parameters and dirty state.
2. Reuse `validation_toolkit.audit_instance_overlaps` with generated fence AABB records and actual building AABB records plus the configured `clearance_cm`. Broad-phase positives need narrow-phase/intended-contact review. Assert zero intersections, minimum clearance, every intended building inside and an open gate gap as separate checks. AABBs are conservative screening, not proof for concave geometry.
3. Reuse `validate_pcg_seeds` or the existing idempotence loop: cleanup → confirm zero residual generated actors → generate → wait idle; repeat with the same seed and compare stable counts, transforms, materials, collision and digest; then reload and rerun checks plus cleanup/generate.
4. Verify intended collision, then real navigation/traversal for the gate opening (see `navmesh-verification`). Save only owned validated packages.

Observed T08.12f: 32 manual fence actors removed; the enclosure produced 72 ISM instances with `BlockAll`, 18/18 houses inside, 0 intersections, 159.2 cm minimum AABB clearance and gate opening preserved. Session observations, not universal values; no new executable helper required.
