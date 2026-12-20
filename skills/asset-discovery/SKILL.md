---
name: asset-discovery
description: "Find commercial-use game assets through Unreal MCP, Fab, Quixel, Poly Haven, ambientCG and CC0 packs."
---

# Asset discovery
Read asset-licensing. Search project registry first, then shared cache/index, then providers. Resolve paths on the Unreal host (%LOCALAPPDATA%/UnrealAssetLibrary on Windows); discover actual native shell and asset tools.
- For concept reconstruction and detail passes, read the detailed reference-driven selection workflow before searching. Prefer existing compatible assets, then licensed cached resources, then external acquisition.
- Shortlist by role, source, commercial eligibility, format, visual match, dimensions, LOD/material/rig and integration effort. Verify actual payload and contents, not thumbnails or metadata; pin GitHub revisions and reject LFS pointers as payload.
- Reject unknown provenance; no paid or third-party generative services without authorization. Reserve proxies for explicit blockout.
- Discover shared skills via available loader or native AgentPluginToolset ListCapabilities/GetCapabilities; native ListSkills alone may omit shared skills.

## Required on-demand procedures
Read [detailed workflow and retained evidence](references/detailed-workflow.md) for the applicable operation before acting. Load only relevant sections when supported.


For reusable lessons follow skill-maintenance.
