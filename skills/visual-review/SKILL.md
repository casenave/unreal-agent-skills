---
name: visual-review
description: "Inspect the actual Unreal viewport and asset appearance with verifiable image feedback."
---

# Visual review

Flag placeholders, repetitive materials, weak assets and stylistic mismatches in actual captures; route correction to art-iteration and asset-discovery. Never certify placeholders as final.
Discover native SceneCaptureDiagnosticsSkill and actual schemas. Use ListEditorViewports and CaptureEditorViewport (bShowUI=false) for editor art; CaptureGameViewport for PIE. Offscreen Capture is diagnostic only: temporal history and camera postprocess differ.
- For reference reconstruction establish a persistent comparison camera. Compare reference, previous and current actual pixels under matching pose, FOV, aspect, exposure and capture method; changed-camera exploration is separate evidence. Diagnose capture limitations before changing art.
- Preserve camera, aspect ratio, world and rendering metadata. Compare actual pixels against reference and preceding iteration; include player-height views and multiple frames for temporal effects.
- For multiple candidate previews or fixed-view captures use [image checks and contact sheets](references/image-checks.md) if supported. Check for invalid/blank captures before judging art; automated flags never replace seeing the actual pixels.
- Large images can fail forwarding. Read the image transport reference before fallback; never claim visual inspection from metadata or a file path alone. Mark visual criteria NOT TESTED if pixels or vision are unavailable.
- Coordinate captures with other agents; do not alter their viewport/session without permission. For large scenes inspect clean captures and isolate geometric defects.
- Compare packaged frames separately when requested; visual diagnostics do not measure performance.

## On-demand references
Use the [procedure index](references/detailed-workflow.md) to load only the files needed before acting.
- [image-transport.md](references/image-transport.md)

For significant reusable lessons, follow skill-maintenance.
