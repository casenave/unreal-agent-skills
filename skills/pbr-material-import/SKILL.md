---
name: pbr-material-import
description: "Build Unreal PBR materials, reusable Material Functions/graphs, instances, Substrate and texture imports; verify rendering."
---

# PBR material import

Read native material skills and verify texture provenance. Reuse a suitable parameterized parent or create a scoped test material. Inspect map conventions and packed channels; use sRGB for base color, linear data for normal and mask maps, appropriate compression and sampler types. Verify normal convention, connect correct channels, use metallic only where appropriate and avoid unnecessary displacement.

Inspect actual expression classes, properties and pins; verify graph connections, instance overrides, compilation and saved assets. Capture actual rendered appearance using visual-review, not metadata alone. Calibrate tiling to mesh UVs and real-world dimensions; compare unlit/base color and lit views to distinguish material faults from lighting/exposure.

For detailed architectural shells, texture large surfaces; consider world-aligned functions for differently scaled geometry. Inspect imported FBX material slots and supplied textures before repairing missing materials. Preserve original meshes and UVs. Avoid unrelated shared parent edits; coordinate ownership and prefer scoped instances. Measure shader cost if needed.


For significant reusable lessons, follow skill-maintenance.

For reusable parent Material/MaterialFunction graphs, instances and Substrate routing beyond texture import, load [native material graph workflow](references/native-material-graphs.md). Prefer parameterized shared parents with isolated instance edits; do not migrate existing materials to Substrate without a stated reason and compiled visual comparison.

## Conditional mandatory references

Only matching rows trigger a read; follow the shared unreal-mcp-workflow protocol.

| Task condition | Required reference |
|---|---|
| Before creating/editing material functions, shared material graphs, instances or Substrate, MUST read | [`references/native-material-graphs.md`](references/native-material-graphs.md) |
| Before importing PBR textures or applying native material/FBX repair recipes, MUST read | [`references/validated-recipes.md`](references/validated-recipes.md) |
