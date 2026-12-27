---
name: visual-review
description: "Inspect the actual Unreal viewport and asset appearance with verifiable image feedback."
---

# Visual review

Flag placeholders, repetitive materials, weak assets and stylistic mismatches in actual captures; route correction to art-iteration and asset-discovery. Never certify placeholders as final.
Discover native SceneCaptureDiagnosticsSkill and actual schemas. Use ListEditorViewports and CaptureEditorViewport (bShowUI=false) for editor art; CaptureGameViewport for PIE. Offscreen Capture is diagnostic only: temporal history and camera postprocess differ.
- For reference reconstruction establish a persistent comparison camera. Compare reference, previous and current actual pixels under matching pose, FOV, aspect, exposure and capture method; changed-camera exploration is separate evidence. Diagnose capture limitations before changing art.
- Preserve camera, aspect ratio, world and rendering metadata. Compare actual pixels against reference and preceding iteration; score or describe visual gaps independently of technical checks; include player-height views and multiple frames for temporal effects.
- For multiple previews/captures use [image checks and contact sheets](references/image-checks.md) if available; automated flags never replace real pixels.
- Large images can fail forwarding. Read the image transport reference before fallback; never claim visual inspection from metadata or a file path alone. Mark visual criteria NOT TESTED if pixels or vision are unavailable.
- Coordinate captures with other agents; do not alter their viewport/session without permission. For large scenes inspect clean captures and isolate geometric defects.
- Compare packaged frames separately when requested; visual diagnostics do not measure performance.
- Before judging Web/Wasm/WebGPU or packaged rendering against editor/desktop views, read [web build parity](references/web-build-parity.md): fixed-pose before/after pixels, target-only black backgrounds, desktop non-regression and untested renderers stay explicit.


For significant reusable lessons, follow skill-maintenance.

## Conditional mandatory references

Only matching rows trigger reads.

| Task condition | Required reference |
|---|---|
| Before capturing editor or PIE frames, MUST read | [`references/capture-basics.md`](references/capture-basics.md) |
| Before comparing Web/Wasm/WebGPU or packaged frames with editor/desktop renders, MUST read | [`references/web-build-parity.md`](references/web-build-parity.md) |
| Before using a client-specific image capture transfer, MUST read | [`references/chatgpt-capture.md`](references/chatgpt-capture.md) |
| Before comparing captured views against concept/reference images, MUST read | [`references/concept-comparison.md`](references/concept-comparison.md) |
| Before selecting a specialized visual-review procedure, MUST read | [`references/detailed-workflow.md`](references/detailed-workflow.md) |
| Before batch checking multiple captured images, MUST read | [`references/image-checks.md`](references/image-checks.md) |
| Before iterating edits using image-based feedback, MUST read | [`references/image-feedback-loop.md`](references/image-feedback-loop.md) |
| Before transporting large screenshots or recovering image payload failures, MUST read | [`references/image-transport.md`](references/image-transport.md) |
| Before inspecting visual issues in large generated scenes, MUST read | [`references/large-scene-diagnostics.md`](references/large-scene-diagnostics.md) |
| Before checking rendered quality against a target build, MUST read | [`references/quality-and-build-parity.md`](references/quality-and-build-parity.md) |
| Before collecting evidence for visual effects, MUST read | [`references/vfx-evidence.md`](references/vfx-evidence.md) |
