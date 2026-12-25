# Validated recipes and retained workflow evidence

Historical procedures and observations retained from the original skill. Project names, paths, versions and tool names below describe the tested environment, not universal requirements. Discover current capabilities before reuse; unverified runtime limitations remain open.

Inspect source/target skeletal meshes, actual skeleton and animation asset class. Quaternius Universal Animation Library Standard contains an Unreal-specific FBX; use native SkeletalMeshToolset.ImportFile with animations and separate folder. Read Python read_me and symbol schemas. Create empty IK Rig and retargeter assets using discovered factories (IKRigDefinitionFactory, IKRetargetFactory) and AssetTools.create_asset, no overwrite. Use IKRetargetEvaluationToolset.AutoGenerateRetargetAssets for the source and target meshes; inspect characterization, chain maps and warnings. Save rigs. Use RunBatchRetargetWithResults for a small test animation with source AssetData, target path, no overwrite. Verify status Retargeted, target skeleton, length and sample frames, save and inspect thumbnail. Tested Quaternius Walk_Loop to SKM_Manny_Simple, 1.33 s, 40 sampled frames, SK_Mannequin. A pose thumbnail does not prove animation quality; assess movement and foot sliding via video/PIE before bulk retarget. Do not overwrite existing animations or rigs.

## Phase D follow-up
Real PIE stills and native MP4 recording are available (see visual-review). For animation validation, capture representative poses and inspect actual temporal frames before claiming foot contact, root motion or smoothness. Recording alone is not video analysis; sampled MP4 frame extraction remains unvalidated.

## Continuous improvement
If this workflow reveals a reproducible improvement, obsolete instruction or avoidable failure, read the `skill-maintenance` skill and follow its evidence and contribution protocol. Do not edit the deployed checkout directly.

## Representative retargeting validation (T08.11, UE 5.9)

- Retarget one representative clip before processing multiple animation clips. Verify target skeleton compatibility, root motion policy, scale, reference pose, loop continuity and actual locomotion (idle/walk/run transitions) in the target Animation Blueprint, not only the retargeter preview.
- Reuse a compatible shared skeleton and Animation Blueprint across characters when verified; create an owned variant only for genuine per-character differences. Validate one representative character end-to-end before batch integration.
- Missing optional bone warnings can be non-fatal when the target skeleton legitimately omits those bones; distinguish them from real defects such as missing required chains, wrong reference pose, scale/root-motion mismatch, broken poses or foot sliding. Inspect actual sampled poses and PIE behavior rather than treating warning count alone as proof.

## Animation quality gate
Read the current native Control Rig/Sequencer and animation graph skills when applicable. Test a freshly spawned character in its target animation Blueprint, not only the retargeter preview. Check skeleton hierarchy, retarget pose, root motion policy, loop continuity, foot locking and pose at several sampled times; test transitions and montage events in actual gameplay. Distinguish an engine-verified pose from a visual impression. Do not copy a third-party animation without verifying its license.
