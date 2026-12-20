# Validated recipes and retained workflow evidence

Historical procedures and observations retained from the original skill. Project names, paths, versions and tool names below describe the tested environment, not universal requirements. Discover current capabilities before reuse; unverified runtime limitations remain open.

Read native MaterialBasicsSkill. Reuse an existing suitable parameterized parent or make a dedicated test material. For ambientCG 1K JPG import BaseColor, NormalDX, Roughness and AO through TextureToolset.ImportFile. BaseColor sRGB=true, TC_Default; NormalDX sRGB=false, TC_Normalmap; Roughness and AO sRGB=false, TC_Masks. Read back settings and save. Inspect expression classes and node properties. Create TextureSampleParameter2D parameters in group PBR, assign textures and sampler types Color/Normal/Masks. Connect RGB to BaseColor and Normal, R to Roughness and AmbientOcclusion. Use metallic map only when appropriate, default dielectric otherwise; avoid displacement until explicitly needed. LayoutExpressions, Recompile, save, verify actual pin connections and shader/thumbnail. Use CaptureAssetImage and forward actual image content, not only metadata. Tested PavingStones036 in /Game/MCPValidation/ambientCG. Do not modify existing production materials during validation.

## Phase C lesson (2026-12-16)
GameFactoryLab: M_MossyPaving created from four verified ambientCG maps using shared import_cached.py, separate texture folders/receipts, MaterialEditingLibrary.create_material_expression and connect_material_property; TextureCoordinate tiling=3 on both axes, connect Coordinates, check compile result and save. Applied to sanctuary platform and confirmed in real viewport and PIE. Read property state after texture changes; distinguish material compilation success from visual quality. Tiling is a function of actual mesh UVs and dimensions, not universal; calibrate to real-world scale. If material appears too blue/pale or relief weak, compare lighting-only/BaseColor and inspect lighting/exposure, rather than blindly changing texture color. Avoid editing shared production materials for an experiment.

## Textured architectural shell and FBX material repair
Do not leave large primitive surfaces untextured in a detailed reconstruction. For differently scaled architectural primitives prefer native world-aligned material functions at a consistent world-space size (cm). UE 5.9 tested paths /Engine/Functions/Engine_MaterialFunctions01/Texturing/WorldAlignedTexture.WorldAlignedTexture and WorldAlignedNormal.WorldAlignedNormal; inspect actual input/output names before wiring (TextureObject, TextureSize, XYZ Texture in the tested version). Use texture object parameters, correct sRGB/compression, separate normal function, verify shader and actual render. MetalPlates013 (deck, 160 cm) and MetalPlates003 (walls, 200 cm) from ambientCG were tested; roughness multiplier/tint chosen for the reference, not universal. Inspect FBX imported material instances: a white thumbnail despite supplied base color/normal/metallic/roughness/AO maps is a warning. In Hangar03 the robot and hoist needed dedicated PBR materials wired from supplied textures, preserving UVs and meshes. Verify correct slot assignment; preserve original assets. Coordinate ownership of materials and texture properties across chats, since shared asset edits affect every instance; prefer a project-local material or instance where appropriate.

## Preview-sphere trap in provider caches (verified 2026-12-20, UE 5.9)
ambientCG cache folders (UnrealAssetLibrary) can hold two different PNG kinds: `maps/<Mat>.png`
is a **preview sphere render** (round ball on transparent/black background), while the tileable
source lives inside `<Mat>/<Mat>_1K-JPG.zip` (…_Color.jpg, _NormalDX.jpg, _Roughness.jpg). Importing
the preview PNG as BaseColor produces wrong albedo (wrong hue, baked sphere edges) that looks like a
lighting/exposure fault downstream. Before importing any cached texture, open or decode the file and
confirm it is a flat tile; if it is a preview, extract the ZIP and import the `_Color/_NormalDX/_Roughness`
JPGs instead. Verify by reading the imported texture back visually (capture or pixel stats), not by
import success. Same check applies to any provider whose cache mixes previews and payloads.

## Packed RMA channel safety
When a master material exposes one packed RMA parameter, feeding a single-channel Roughness JPG
makes the master's metallic channel read roughness values (wet/metallic look on concrete). Pack a
proper RMA (R=AO or 1.0, G=roughness, B=0 for dielectric) with a small image step and import that as
the RMA texture; keep Metallic scalar at 0 as a second guard. Validate with a lit capture, not with
parameter readback.

## Continuous improvement
If this workflow reveals a reproducible improvement, obsolete instruction or avoidable failure, read the `skill-maintenance` skill and follow its evidence and contribution protocol. Do not edit the deployed checkout directly.

## Reusable materials and rendering validation
Prefer a suitable existing master material or a scoped parameterized parent and instances. Inspect textures and packed channel conventions rather than assuming roughness/metallic/AO ordering; verify normal convention, sRGB, sampler type and scale from actual content. Verify graph connections, instance overrides, compilation and the rendered result under controlled lighting; compare base color/unlit and lit views to separate texture and lighting faults. Check shader cost via performance-profiling if needed. Avoid changing unrelated shared parents.
