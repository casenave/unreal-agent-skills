---
name: asset-import
description: "Download, verify, cache and import external assets into Unreal without duplication or overwrites."
---

# Asset import
Apply asset-licensing and reuse the verified asset-discovery shortlist when available; run discovery only if selection or provenance is missing. Resolve paths on the Unreal host, not the remote client. Discover configured caches, native import tools and other authorized integrations in all cases. If installed, also reuse UnrealAssetLibrary (Windows default: `%LOCALAPPDATA%/UnrealAssetLibrary`) for supported operations; choose the appropriate import route for each asset, not a single exclusive backend. Inspect existing scripts and actual shell/import schemas before execution.
- Check registry and cache first; apply asset-licensing and verify payload/hash and dependencies. Read the detailed import procedure before downloading or invoking scripts.
- Define manifest with input hash, target package, format, scale/axis, materials, skeleton/animation, LOD and collision. Discover real importer options; test one representative asset before bulk import.
- Reuse compatible assets; refuse occupied destinations rather than overwrite. Distinguish reimport from new import. Reconcile registry and receipts after timeout; partial failure is not automatically rolled back.
- Verify package names, classes, material slots, dependencies and actual rendering. Return actual asset paths, receipts and unresolved issues to the calling specialist; route material or skeletal repair to the relevant specialist. Follow detailed Fab, parallel import and Effekseer procedures when applicable; read effekseer-import for effects.


For significant reusable lessons, follow skill-maintenance.

## Conditional mandatory references

Only matching rows trigger a read; follow the shared unreal-mcp-workflow protocol. Do not load unrelated references.

| Task condition | Required reference |
|---|---|
| Before downloading, importing or reimporting external assets, MUST read | [`references/detailed-workflow.md`](references/detailed-workflow.md) |
| Before reimporting merged skeletal meshes/outfits via Interchange or filtering exposed skin regions, MUST read | [`references/skeletal-reimport-integrity.md`](references/skeletal-reimport-integrity.md) |
