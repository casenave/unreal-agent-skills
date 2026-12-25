# Skeletal mesh reimport integrity and exposed skin (T08.12f, UE 5.9 observed)

Use before reimporting merged modular characters or changing which base-body regions are skinned into a slot.

## Preserve baseline contracts

- Back up owned SkeletalMeshes and record package hashes plus skeleton, material-slot list, PhysicsAssets, bounds and reference-pose scale before mutation. Discover the live native Interchange/reimport contract and reuse the existing stored import pipeline/options instead of inventing options or assuming UI defaults.
- Reimport through the stored pipeline when observed to preserve the shared skeleton, material slots and PhysicsAssets; re-read actual fields after import and after save/reload. Never overwrite unrelated or unowned assets.

## Exposed skin by bone, not whole-mesh inclusion

- A merged outfit can contain only selected regions of the base body. In T08.12f the merge retained only base-weighted `Head`/`neck_01` in slot 1; outfits without hand geometry therefore lacked forearms/hands. Including the whole base body restored hands but caused torso poke-through.
- Declare the exposed skin regions per mesh as an explicit bone/section filter derived from the actual skeleton (observed regions included `lowerarm_*`, `hand_*` and finger bones in addition to head/neck; names are skeleton-specific). Keep outfit sections and material slots separate unless the merged result is verified.
- Do not fix missing limbs by scaling, hiding actors or patching placed instances, and do not hide poke-through with an extra opaque layer without checking the real mesh/slot source.

## Integrity checks

- Verify exported/reimported mesh sections and weight/skin bindings, skeleton identity, material-slot count/identity, PhysicsAssets, bounds and reference pose before bulk application.
- Validate every character individually from front and back in readable captures: forearms/hands present, no torso poke-through, intended outfit visible. Static editor captures do not prove animation: also run owned PIE, confirm the target AnimBlueprint is active and bones actually move while the character travels.
- Preserve animation assets/rigs and avoid overwriting shared skeletons. Report any untested runtime/audio criteria separately.

Observed T08.12f: four `SKM_*_Complete` meshes reimported through the stored pipeline with the shared skeleton, four material slots and PhysicsAssets preserved; 8/8 NPCs checked front/back, hands/forearms present and no torso poke-through, with PIE bone motion verified separately.
