---
name: effekseer-import
description: "Import licensed Effekseer effects into compatible Unreal projects and verify runtime rendering."
---

# Effekseer import

Read asset-licensing; distinguish plugin code from effect content licenses. For new effects consult niagara-authoring before choosing a plugin-dependent path. Preserve existing verified collections and converters; do not silently migrate them.

Discover compatible plugin build, converter, import tooling and actual host paths. Discover authorized compatible tooling regardless of adapter availability. If available, also reuse UnrealAssetLibrary and its verified Effekseer scripts (Windows default: `%LOCALAPPDATA%/UnrealAssetLibrary`) for supported operations; this does not exclude native Niagara or other suitable integrations. Verify versions, archive provenance, hashes and dependencies before installation; never overwrite existing assets or restart the editor without permission. Convert verified effects, preserve relative resource paths, import textures before effects into a scoped folder. Verify references, resource arrays and receipts; reconcile partial failures before retrying.


For significant reusable lessons, follow skill-maintenance.

## Conditional mandatory references

Only matching rows trigger a read; follow the shared unreal-mcp-workflow protocol. Do not load unrelated references.

| Task condition | Required reference |
|---|---|
| Before importing existing Effekseer assets or configuring their runtime effects, MUST read | [`references/validated-recipes.md`](references/validated-recipes.md) |
