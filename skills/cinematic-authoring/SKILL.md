---
name: cinematic-authoring
description: "Create and verify Unreal Sequencer cinematics, camera cuts, bindings, keyframes, Control Rig and authorized render output."
---

# Cinematic authoring

## Workflow

Read unreal-mcp-workflow and visual-review; discover native Sequencer core, bindings, camera, keyframing, Control Rig and movie render skills. Establish shot intent, duration, aspect, frame rate, camera path and intended output. Do not move another session's camera or alter unrelated sequence assets.

- Inspect existing sequence, bindings and actors; create an isolated sequence if needed. Distinguish possessable vs spawnable, binding proxy vs binding identifiers, tick resolution vs display rate, local vs world transforms. Discover actual section/channel APIs (particularly when Python wrapper behavior differs from C++).
- Build shot in coherent steps: camera pose and lens, cut track, transform keys and easing, animation/Control Rig, audio and events as requested. Verify actual binding resolution, time ranges, key positions, playable start/end and intended frame; handle existing sequences without destructive replacement.
- Play/scrub in owned context; capture representative actual frames, check framing, clipping, continuity, occlusion, timing and transitions. A created sequence is not proof of correct playback or rendered video. If render authorized inspect actual render settings, output directory and artifact; verify frame count/duration and sample frames when a decoder is available. Preserve source sequence and report unresolved visual or timing gaps.

For significant reusable lessons, follow skill-maintenance.

## Native sequence composition

For reusable sequences/subsequences, tagged bindings, event tracks, cameras and Control Rig, load [Sequencer recipes](references/native-sequencer.md) on demand. Keep execution and verification rules in unreal-mcp-workflow.

## Conditional mandatory references

Only matching rows trigger a read; follow the shared unreal-mcp-workflow protocol. Do not load unrelated references.

| Task condition | Required reference |
|---|---|
| Before creating or editing reusable sequences, tracks, bindings, events, cameras or Control Rig keyframes, MUST read | [`references/native-sequencer.md`](references/native-sequencer.md) |
