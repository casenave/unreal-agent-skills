---
name: visual-review
description: "Inspect the actual Unreal viewport and asset appearance with verifiable image feedback."
---

# Visual review

Flag placeholders, repetitive materials, weak or missing assets and stylistic mismatches in actual captures. Route these findings to asset-discovery and art-iteration for licensed replacements; do not certify placeholders as final.
Discover native SceneCaptureDiagnosticsSkill and actual schemas. Use ListEditorViewports and CaptureEditorViewport (bShowUI=false) for editor art; CaptureGameViewport for PIE. Offscreen Capture is diagnostic only: temporal history and camera postprocess differ.
- Preserve camera, aspect ratio, world and rendering metadata. Compare actual pixels against reference and preceding iteration; include player-height views and multiple frames for temporal effects.
- Large images can fail forwarding. Read the image transport reference before fallback; never claim visual inspection from metadata or a file path alone. Mark visual criteria NOT TESTED if pixels or vision are unavailable.
- Coordinate captures with other agents; do not alter their viewport/session without permission. For large scenes inspect clean captures and isolate geometric defects.
- Read the relevant validated procedure before gameplay recording, VFX evidence, concept comparison or image repair. Compare packaged frames separately when requested; visual diagnostics do not measure performance.

## Required on-demand procedures
Read [detailed workflow and retained evidence](references/detailed-workflow.md) for the applicable operation before acting. Load only relevant sections when supported.
- [image-transport.md](references/image-transport.md)

For reusable lessons follow skill-maintenance.
