---
name: effekseer-import
description: "Import licensed Effekseer effects into compatible Unreal projects and verify runtime rendering."
---

# Effekseer import

Read asset-licensing; distinguish plugin code from effect content licenses. For new effects consult niagara-authoring before choosing a plugin-dependent path. Preserve existing verified collections and converters; do not silently migrate them.

Discover compatible plugin build, converter, import tooling and actual host paths. Discover authorized compatible tooling regardless of adapter availability. If available, also reuse UnrealAssetLibrary and its verified Effekseer scripts (Windows default: `%LOCALAPPDATA%/UnrealAssetLibrary`) for supported operations; this does not exclude native Niagara or other suitable integrations. Verify versions, archive provenance, hashes and dependencies before installation; never overwrite existing assets or restart the editor without permission. Convert verified effects, preserve relative resource paths, import textures before effects into a scoped folder. Verify references, resource arrays and receipts; reconcile partial failures before retrying.

## On-demand references

Read [validated recipes and runtime caveats](references/validated-recipes.md) before using the tested plugin/importer or configuring runtime components. Verify system material defaults, emitter linkage, activation/restart and actual PIE visibility in an isolated owned session. Test standalone and packaged visibility separately; do not infer runtime success from import success. Compare equivalent effects and triggers before measuring performance.

For significant reusable lessons, follow skill-maintenance.
