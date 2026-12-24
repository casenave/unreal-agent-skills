# Asset-first provider and selection guide

Provider names below are discovery leads, not verified live integrations or blanket license grants. Combine available native tools, configured libraries, optional adapters such as UnrealAssetLibrary, and authorized external catalogs. An installed adapter never limits the search to its supported providers. Discover actual tools, official interfaces and current terms before access; never invent APIs, bypass authentication, scrape against terms or buy/accept contracts without approval.

## Acquisition hierarchy

1. Reuse suitable existing project assets.
2. Search local asset libraries and professional asset repositories.
3. Adapt and compose assets using native Unreal mechanisms.
4. Create new assets only when existing resources are unsuitable.

Apply this principle to audio, characters, animations, meshes, materials and VFX. Prefer targeted downloads over multi-GB collections; verify licenses per asset.

| Category | Candidate catalogs |
|---|---|
| Meshes and environments | Fab, Quixel Megascans, Poly Haven, Quaternius, Kenney, OpenGameArt, Sketchfab, itch.io |
| Materials, HDRI and decals | ambientCG, Poly Haven, TextureCan, Fab |
| Characters and animation | Mixamo, Quaternius, CMU Motion Capture Database, Fab |
| VFX | Fab Niagara collections, Effekseer collections, OpenGameArt |
| Audio | OpenGameArt, Freesound, Sonniss, Fab, Pixabay, Kenney |
| UI and icons | Kenney, Game-icons.net, OpenGameArt, itch.io, Fab |

## Search and selection
1. Define role, style, scale, gameplay constraints and performance budget; batch needs into an inventory.
2. Inspect project registry, local library and cache, then relevant external catalogs. Compare multiple candidates when useful. Record access limitations; do not claim a search was performed when tools are absent.
3. Compare artistic fidelity, coherence, license, format, dimensions, topology, textures/PBR, LOD/Nanite, collisions, rig compatibility, audio quality and integration cost as applicable.
4. Prefer CC0 when quality is sufficient; accept commercial-use licenses only with their conditions satisfied. Reject unknown, editorial-only and noncommercial licenses. Verify item-level terms and source redistribution restrictions.
5. Acquire through authorized interfaces, cache by stable source/version/hash, and record author, source URL, license/attribution, acquisition date, dependencies, formats, import settings, transformations and Unreal paths. Distinguish original recordings/files from previews or streamed derivatives. Reuse existing imports; avoid duplicate textures and materials.
6. Import via asset-import and relevant specialist; verify actual appearance, sound or behavior. Repeat search during art iteration when a resource is weak or missing.

## Fallback gate
Broaden search, adapt an existing asset, assemble modular assets, or adjust materials first. Procedural geometry is suitable for blockouts and genuinely parametric structures. If complex custom 3D modeling is needed, explain the search outcome, alternatives, expected quality/cost and obtain user approval before proceeding, including Blender or programmatic mesh creation. AI generation requires available authorized capability. Explicitly label temporary placeholders; never present them as final.

No provider access, download or import is certified by this guide; use current tool discovery and retain actual evidence.
