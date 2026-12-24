# Agent bootstrap (persistent instructions)

The canonical skill repository is shared across agents. Each harness needs a small stable instruction block so the skills are actually read, even when the working directory is an unrelated Unreal project. Add the common block below to existing instructions, avoiding duplication or replacing unrelated instructions. Reload the client/session afterward. The repository AGENTS.md is not automatically visible from every Unreal project.

## Common instruction block

For Unreal Engine work, discover the shared Unreal skills, read the relevant current skills before acting, and discover native MCP tool schemas. Use the existing shared skills via the local skill loader if accessible; otherwise use AgentPluginToolset.ListCapabilities/GetCapabilities through Unreal MCP. Determine whether clients share an editor before any mutation. Preserve the configured keyboard layout, user assets and other sessions' work. When a significant workflow reveals a tested reusable improvement, read skill-maintenance and follow its contribution protocol (separate worktree or repository connector, branch, PR, evidence). Never edit or switch branches in the deployment checkout. Normal structural CI runs on PRs; do not change CI configuration without authorization. If there is no new lesson, do not create a PR. If a capability is unavailable, state the limitation rather than assuming success.

For every live editor mission read unreal-mcp-workflow first, and its Python batching reference before repeated operations. Batch more than five actors/components by default; document concrete exceptions. For image-driven work read art-iteration and its concept-reconstruction reference before building. Skill discovery alone is not skill execution.

Asset-first: search project, cache and relevant catalogs before creating complex assets; obtain user approval before complex custom 3D modeling. Read asset-discovery and verify actual integrated results.

## Where to add it

- ChatGPT: project instructions for Unreal MCP automation. Keep current project-specific rules; instruct the agent to read the current shared skills via MCP instead of relying on historic copies.
- OpenCode: global AGENTS.md at `%USERPROFILE%\.config\opencode\AGENTS.md` or the project AGENTS.md. Keep existing discovery configuration; no new model or MCP configuration is required. See https://opencode.ai/docs/instructions.
- Pi: global AGENTS.md at `%USERPROFILE%\.pi\agent\AGENTS.md` or project AGENTS.md, subject to the installed version/configuration. Keep existing discovery configuration.
- Hermes: configure `skills.external_dirs` using `scripts/Install.ps1 -Targets Hermes -Apply` after physical publication. Add the common instruction block to the persistent instructions supported by the installed Hermes version. Do not direct `skill_manage` or skill creation into the published directory; use the canonical Git contribution workflow instead. Verify `hermes skills list` and the read-only smoke test in a fresh session.
- Another client: its equivalent persistent project/global instructions. Only invoke the block for Unreal tasks.

## Smoke test (read-only)

Start a fresh session in each client and ask it to list the shared skills, read skill-maintenance, identify how it would contribute an update without modifying the deployed checkout, and report current access limitations. Where a local Git checkout is available, also report its HEAD commit. For remote MCP, inspect ListCapabilities and read GetCapabilities for skill-maintenance; only report revision if it can be verified independently on that host. Do not change any Unreal scene or create a test PR solely for this smoke test.

A successful discovery test does not prove that native tool invocation, reference reads or image delivery work end-to-end. Validate those separately during actual workflows.

## Production library expansion
The common bootstrap should also direct agents to `unreal-mcp-workflow` for live-editor execution, `game-production` for end-to-end games, then relevant shared and engine-native domain skills on demand. See compatibility.md and migration-plan.md. Clients that cannot read linked references should report this and use an authorized repository or host file read. Refresh older persistent instructions to include the asset-first gate. For OpenCode/Pi, preview scripts/Install-AgentInstructions.ps1 then apply with -Apply if authorized; other clients require their supported instruction update. Skill synchronization alone does not refresh persistent instruction blocks. Verify a fresh session can select the new workflow and resolve its reference; do not reinstall MCP or recreate skill folders unnecessarily.

## Conditional references and access smoke test

All shared skills use the coordinator's mandatory conditional reference-loading protocol. A SKILL.md read does not imply its linked files were read. In OpenCode resolve triggered references under the local skill directory. In MCP use AgentPluginToolset.GetCapabilities for sourceDirectory, then FileSystemToolset.ReadTextFile on the selected reference, following continuation cursors. AgentSkillToolset.GetSkills does not return shared annexes. Smoke-test one real reference read in a fresh session; do not mutate a level or asset. Keep the current deployment's revision distinct from the PR branch.
