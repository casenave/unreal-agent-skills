# Shared Unreal skills
Read relevant skills and native MCP tool schemas before acting. Inspect current state, preserve assets and other agents' work, and verify actual results.
- Skills are the common source of truth independent of client, model and host topology. Keep harness-specific recipes in optional references; discover real capabilities before calling tools.
- At the end of a significant workflow, or after a reproducible failure/correction, read `skills/skill-maintenance/SKILL.md` and follow its contribution protocol. No change is required when nothing new was learned.
- Never commit credentials, caches or private project assets. Work in a topic branch via connector or separate Git worktree/clone: the deployed main checkout is shared and must remain clean.
- Use PRs, preserve prior evidence and limitations, and verify changes before merging.
