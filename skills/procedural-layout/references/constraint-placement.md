# Constraint-driven placement for organic reference art (proposed)

1. Lock camera and human scale; map landmark/sightline, depth zones, paths, clusters and palette. Distinguish intentional straight construction from organic spacing; unseen geometry is not uniquely determined.
2. Record stable mesh/actor IDs, real bounds/pivots, frame, seed, owned regions. Hard constraints: scope/ownership, no duplicates, walkable corridors/entrances, slope/ground contact, clearance and collision. Soft: silhouette, landmark visibility, plausible irregular spacing/rotation/scale, functional clusters, palette/density.
3. Dry-plan one bounded deterministic batch via native PCG grammar/spline or seeded rejection sampling/spatial bins: landmarks/structures, paths, then smaller props/scatter. Report requested/placed/rejected counts and failures. Revise infeasible layouts; never silently relax hard constraints. AABB/projected points screen candidates, not proof of contact/visibility.
4. Apply scoped deltas via native/internal tools or verified equivalent Python. Preserve unrelated work and editability. Consider ISM/HISM for identical static meshes with shared material/collision; keep interactive/per-actor props distinct. Retain seed/manifest/ownership, reconcile timeout, verify transforms, fixed/player-height real pixels, collision and authorized nav/PIE. Profile separately.

Sources: `docs/upstream-sources.md` (Holodeck CVPR 2024; Epic ISM). No upstream solver/backend or local validation.
