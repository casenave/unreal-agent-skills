# Shared Unreal skills
Read relevant skills and native MCP tool schemas before acting. Inspect current state, preserve assets and other agents' work, and verify actual results.
- Skills are the common source of truth independent of client, model and host topology. Keep harness-specific recipes in optional references; discover real capabilities before calling tools.
- At the end of a significant workflow, or after a reproducible failure/correction, read `skills/skill-maintenance/SKILL.md` and follow its contribution protocol. No change is required when nothing new was learned.
- Never commit credentials, caches or private project assets. Work in a topic branch via connector or separate Git worktree/clone: the deployed main checkout is shared and must remain clean.
- Use PRs, preserve prior evidence and limitations, and verify changes before merging.

- For live editor tasks read `unreal-mcp-workflow` first; use `game-production` for full-game or vertical-slice missions, then load only relevant shared and native skills. Native registry schemas determine API availability; shared skills retain user workflow guardrails.
- Before repeated editor operations read the Python batching reference; batch more than five actors/components by default and document concrete exceptions. For reference-driven art read the concept-reconstruction reference before construction.
- Use `docs/upstream-sources.md` and `docs/compatibility.md` for community adaptations, `evals/README.md` for behavioral checks. Never claim a proposed workflow or external test is locally verified.

- Asset-first is mandatory: search project, cache and relevant catalogs before creating complex assets; obtain user approval before complex custom 3D modeling. Use asset-discovery and verify actual integrated results.
