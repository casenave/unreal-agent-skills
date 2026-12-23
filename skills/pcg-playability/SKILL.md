---
name: pcg-playability
description: "Make procedural Unreal levels playable with generated collision, safe spawn, navigation and traversal tests."
---

# pcg-playability

Read gameplay-authoring, gameplay-testing and procedural-layout. Inspect actual generated components and collision profiles.
- Prefer collision on generated ground and road meshes or dedicated geometry following the terrain. Use simple collision for solid buildings and trunks; preserve doors, arches, stairs and walkable interiors. Verify instanced mesh collision settings and source mesh collision.
- Place PlayerStart on a clear walkable route; trace downward and sweep the actual pawn capsule. Confirm game mode and pawn. Test PIE spawn, movement, jumping, representative routes and obstacle blocking. Preserve AZERTY native movement when requested, arrows and gamepad.
- Generate navigation only when needed; test reachability rather than merely NavMesh presence. Revalidate after regeneration and avoid stale collision proxies.
Evidence: a flat invisible collision floor and central PlayerStart were added to a 2 km greybox after ground traces found no support. This was a temporary workaround; full traversal and building collision remain untested. Do not use a flat proxy for uneven terrain or water crossings.
Proposed next test: regenerate collision with the graph and verify road, bridge, building and vegetation traversal in PIE.

For significant reusable lessons, follow skill-maintenance.
