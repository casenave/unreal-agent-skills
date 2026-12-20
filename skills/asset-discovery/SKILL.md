---
name: asset-discovery
description: "Find commercial-use game assets through Unreal MCP, Fab, Quixel, Poly Haven, ambientCG and CC0 packs."
---

# Asset discovery

Mandatory before complex asset creation, including during polish: define need, inventory project/cache, search relevant external catalogs, compare candidates, verify license, acquire/cache/import and verify in-engine. If access or suitable assets are missing, disclose the gap; never silently substitute complex custom modeling. Obtain user approval before that fallback. Read [provider and selection guide](references/asset-first-catalog.md).
Read asset-licensing. Search project registry first, then shared cache/index, then providers. Resolve paths on the Unreal host; discover actual native shell and asset tools. Discover and combine configured libraries, native MCP tools and authorized external provider interfaces regardless of adapter availability. If installed, also reuse UnrealAssetLibrary (Windows default: `%LOCALAPPDATA%/UnrealAssetLibrary`) for supported cache and acquisition operations. Never restrict candidate search to its providers; select by suitability, quality, license and integration cost. See the detailed workflow.
- For concept reconstruction and detail passes, read the detailed reference-driven selection workflow before searching. Prefer existing compatible assets, then licensed cached resources, then external acquisition.
- Shortlist by role, source, commercial eligibility, format, visual match, dimensions, LOD/material/rig and integration effort. Verify actual payload and contents, not thumbnails or metadata; pin GitHub revisions and reject LFS pointers as payload.
- Reject unknown provenance; no paid or third-party generative services without authorization. Reserve proxies for explicit blockout.
- Discover shared skills via available loader or native AgentPluginToolset ListCapabilities/GetCapabilities; native ListSkills alone may omit shared skills.

## Required on-demand procedures
Read [detailed workflow and retained evidence](references/detailed-workflow.md) for the applicable operation before acting. Load only relevant sections when supported.


For reusable lessons follow skill-maintenance.
