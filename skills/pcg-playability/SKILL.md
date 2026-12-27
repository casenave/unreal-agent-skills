---
name: pcg-playability
description: "Make procedural Unreal levels playable with generated collision, safe spawn, navigation and traversal tests."
---

# pcg-playability

Read gameplay-authoring, gameplay-testing and procedural-layout. Inspect actual generated components and collision profiles.
- Prefer collision on generated ground and road meshes or dedicated geometry following the terrain. Use simple collision for solid buildings and trunks; preserve doors, arches, stairs and walkable interiors. Verify instanced mesh collision settings and source mesh collision.
- Place PlayerStart on a clear walkable route; trace downward and sweep the actual pawn capsule. Confirm game mode and pawn. Test PIE spawn, movement, jumping, representative routes and obstacle blocking. Preserve AZERTY native movement when requested, arrows and gamepad.
- Generate navigation only when needed; test reachability rather than merely NavMesh presence. Revalidate after regeneration and avoid stale collision proxies.
## Validated PCG Primitives recipe (UE 5.9)
- For static meshes, enable Collision on Spawn Assets. When a road Shape Grammar node spawns meshes without collision, disable its internal spawn; connect its Points output to Spawn Assets using the Asset mesh attribute, Collision=true and Uniform Scale=false. Preserve and compare count and transforms. In T7, 7,008 road instances survived regeneration and representative Pawn traces hit the road at its visible elevation.
- For generated DynamicMeshComponents, inspect collision after generation. In editor Python, modify the owning actor and component, call `set_complex_as_simple_collision_enabled(True, True)` then `set_collision_profile_name("BlockAll")` for explicitly identified solid surfaces; exclude water and other nonblocking geometry. Save the level and trace actual surfaces. This worked for 8 solid components; the native Spawn Dynamic Mesh settings exposed no collision property, so this is a post-generation step, not graph-native persistence.
- Avoid arbitrary invisible flat floor proxies (removed in T7); a graph-owned support matching an explicitly planar footprint is a scoped exception (see collision source diagnostics). A ground trace alone is insufficient: use a Pawn capsule overlap/sweep at PlayerStart; T7 required a 30 cm raise to clear the road. Source meshes lacking simple collision (e.g. a sapling) still require separate attention.
- Evidence: the user validated traversal after road collision repair; the regeneration test reproduced static collision, and solid dynamic collision was restored in a bounded pass. After saving, switching levels and reopening T07_RegenerationTest, all 8 solid dynamic components and 10 ISM components retained collision settings; water remained nonblocking. Road/ground traces and spawn capsule clearance passed again. Building/vegetation blocking is not yet exhaustively validated. Reapply the dynamic post-process after any new generation.

- Diagnose ghost collision with independent mesh BVH versus physical traces; repair the owning graph, validate after regeneration, and repeat actual pawn capsule sweeps and PIE traversal. Read [collision source diagnostics](references/collision-source-diagnostics.md) for observed failure conditions and scoped fixes.

For significant reusable lessons, follow skill-maintenance.

## Conditional mandatory references

Only matching rows trigger a read; follow the shared unreal-mcp-workflow protocol.

| Task condition | Required reference |
|---|---|
| Before investigating ghost collisions, visible ground/foot contact or repairing generated blockers, MUST read | [`references/collision-source-diagnostics.md`](references/collision-source-diagnostics.md) |
