---
name: animation-retargeting
description: "Author Animation Blueprints, state machines, blend spaces, montages, Control Rig and locomotion; retarget skeletal animations with native IK."
---

# Animation retargeting

Verify animation licensing and inspect source/target skeletal meshes, skeletons and animation classes. Discover native IK retargeting tools and current Python schemas. Import into a separate folder if needed; create scoped IK rigs and retargeter without overwriting existing assets. Inspect characterization, chain maps, retarget pose and warnings; save rigs.

Test one representative animation before bulk retargeting. Verify retarget status, target skeleton, duration, sampled poses, saved asset, root motion, scale, reference pose, skeleton compatibility and locomotion. Distinguish non-fatal warnings for optional bones absent from the target from actual animation defects. Read [validated recipes](references/validated-recipes.md) for native tool examples, representative validation and temporal capture limitations.

Test a freshly spawned character in its target animation Blueprint, not only the retargeter preview. Check hierarchy, root motion policy, loop continuity, foot locking, transitions and montage events in actual gameplay. Discover native Control Rig/Sequencer and animation graph skills when applicable. Inspect actual temporal frames using visual-review; a thumbnail or recording alone does not establish movement quality. Do not overwrite existing animations or rigs.

For Interchange skeletal-mesh/outfit reimports, exposed bone-region filtering, modular poke-through and preservation of shared skeleton/material slots, read asset-import's [skeletal reimport integrity](../asset-import/references/skeletal-reimport-integrity.md).

For significant reusable lessons, follow skill-maintenance.

For animation state machines, blend spaces, montages and Control Rig authoring (not IK retargeting), load [animation graph workflow](references/native-animation-graphs.md); keep retargeting in this skill and route Sequencer-specific Control Rig keyframing to cinematic-authoring.

## Conditional mandatory references

Only matching rows trigger a read; follow the shared unreal-mcp-workflow protocol. Do not load unrelated references.

| Task condition | Required reference |
|---|---|
| Before authoring, replacing or removing animation state machines, blend spaces, montages, AnimBlueprints or Control Rig graphs, MUST read | [`references/native-animation-graphs.md`](references/native-animation-graphs.md) |
| Before retargeting animations or using native retarget/capture recipes, MUST read | [`references/validated-recipes.md`](references/validated-recipes.md) |
