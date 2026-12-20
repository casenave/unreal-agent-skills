---
name: asset-import
description: "Download, verify, cache and import external assets into Unreal without duplication or overwrites."
---

# Asset import
Read asset-licensing and asset-discovery. Resolve paths on the Unreal host, not the remote client. If installed, reuse the UnrealAssetLibrary adapter (Windows default: `%LOCALAPPDATA%/UnrealAssetLibrary`); otherwise discover configured cache and native import tools. Inspect existing scripts and actual shell/import schemas before execution.
- Check registry and cache first; verify license, provenance, payload/hash and dependencies. Read the detailed import procedure before downloading or invoking scripts.
- Define manifest with input hash, target package, format, scale/axis, materials, skeleton/animation, LOD and collision. Discover real importer options; test one representative asset before bulk import.
- Reuse compatible assets; refuse occupied destinations rather than overwrite. Distinguish reimport from new import. Reconcile registry and receipts after timeout; partial failure is not automatically rolled back.
- Verify package names, classes, material slots, dependencies and actual rendering. Follow detailed Fab, parallel import and Effekseer procedures when applicable; read effekseer-import for effects.

## Required on-demand procedures
Read [detailed workflow and retained evidence](references/detailed-workflow.md) for the applicable operation before acting. Load only relevant sections when supported.


For reusable lessons follow skill-maintenance.
