---
name: asset-discovery
description: "Discover reusable Unreal project assets, Epic samples/templates and licensed Fab, Quixel, Poly Haven, ambientCG and CC0 content."
---

# Asset discovery

Mandatory before complex asset creation, including during polish: define need, inventory project/cache, search relevant external catalogs, compare candidates, verify license, acquire/cache/import and verify in-engine. Acquire in order: reuse suitable existing project assets → search local libraries and professional repositories → adapt/compose with native Unreal mechanisms → create new only when existing resources are unsuitable. Apply this to audio, characters, animations, meshes, materials and VFX. If access or suitable assets are missing, disclose the gap; never silently substitute complex custom modeling. Obtain user approval before that fallback. Read [provider and selection guide](references/asset-first-catalog.md).
Read asset-licensing. Resolve paths on the Unreal host; discover actual native shell and asset tools. Discover and combine configured libraries, native MCP tools and authorized external provider interfaces regardless of adapter availability. If installed, also reuse UnrealAssetLibrary (Windows default: `%LOCALAPPDATA%/UnrealAssetLibrary`) for supported cache and acquisition operations. Never restrict candidate search to its providers; select by suitability, quality, license and integration cost. See the detailed workflow.
- For concept reconstruction and detail passes, read the detailed reference-driven selection workflow before searching.
- For visual/style queries and variants use [semantic asset search](references/semantic-search.md) if enabled, indexed and authorized; otherwise use registry/catalog search.
- Shortlist by role, source, commercial eligibility, format, visual match, dimensions, LOD/material/rig and integration effort. Verify actual payload and contents, not thumbnails or metadata; pin GitHub revisions and reject LFS pointers as payload.
- Pass selected source IDs, license evidence, expected format and integration constraints to asset-import when acquisition is needed; reuse verified existing project assets directly.
- Reject unknown provenance; no paid or third-party generative services without authorization. Reserve proxies for explicit blockout.
- Discover shared skills via available loader or native AgentPluginToolset ListCapabilities/GetCapabilities; native ListSkills alone may omit shared skills.


For significant reusable lessons, follow skill-maintenance.

## Conditional mandatory references

Only matching rows trigger a read; follow the shared unreal-mcp-workflow protocol. Do not load unrelated references.

| Task condition | Required reference |
|---|---|
| Before selecting or acquiring project/catalog assets, MUST read | [`references/asset-first-catalog.md`](references/asset-first-catalog.md) |
| Before searching provider catalogs, importing from discovery, or matching reference-image props, MUST read | [`references/detailed-workflow.md`](references/detailed-workflow.md) |
| Before using native semantic or visual-similarity search, MUST read | [`references/semantic-search.md`](references/semantic-search.md) |
