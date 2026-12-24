---
name: audio-authoring
description: "Design and implement Unreal audio, imported sound assets, MetaSounds graphs, spatialization, mix and playback verification."
---

# Audio authoring

## Workflow

Use asset-discovery for existing licensed recordings, music, ambience and sound effects before custom production; compare audible quality, loopability and license. Prefer quality recorded samples for realistic environmental audio; do not synthesize artificial WAV placeholders unless explicitly requested or justified by the artistic direction. Use native MetaSounds for playback, variation or genuinely procedural sound, not as a substitute for suitable recordings.

Use unreal-mcp-workflow and asset-licensing. Discover native MetaSound fundamentals, workflows, recipes, trigger topology, presets and performance skills and available authoring/inspection/discovery toolsets. MetaSounds is procedural graph authoring, not catalog search or generative AI; never imply an unapproved service was used.

- Establish an event-to-sound inventory: gameplay feedback, ambience, voices, music transitions, UI and spatial sources. Specify expected trigger, variation, attenuation, concurrency and mix priority. Inspect existing SoundWaves, cues, MetaSounds, buses and classes before creation.
- Import licensed samples with provenance; verify duration, channel count, loop boundaries and format. Build a minimal native MetaSound source or reuse a sound asset. Discover available node classes, pin types, interfaces and pages; connect trigger/data paths, set defaults, read graph back, compile/render if supported, then save only intended assets. Expose parameters needed by gameplay.
- Test real trigger, retrigger, stop, looping, attenuation and transition in an owned session. Detect excessive simultaneous voices, abrupt cuts, clipping, silent events and absent assets. If an audio capture/listen pathway is available, listen to a representative sample or measure levels; a log or screenshot proves routing/state, not audible quality. State audio verification unavailable if no actual audio evidence.
- Profile voice count and runtime cost under representative load. Verify native playback in packaged build when shipping; avoid external calls and paid assets unless authorized. New graph and audio evaluation recipes require target testing.

For significant reusable lessons, follow skill-maintenance.

## Native procedural audio

For reusable patches/sources, presets, graph parameters, gameplay events, spatial playback and mixing, load [MetaSounds recipes](references/native-metasounds.md) only when needed. Use the common native workflow for batching and readback.

## Conditional mandatory references

Only matching rows trigger a read; follow the shared unreal-mcp-workflow protocol. Do not load unrelated references.

| Task condition | Required reference |
|---|---|
| Before creating or editing MetaSound graphs, presets, parameters, procedural variation or mixing, MUST read | [`references/native-metasounds.md`](references/native-metasounds.md) |
