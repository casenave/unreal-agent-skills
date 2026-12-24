# Mandatory conditional reference loading

This protocol applies to every shared skill. Reference files are operative instructions when their triggering operation is selected, not optional background reading.

1. Select the skills needed for the current operation (workflow coordinator for live editor work); read their current SKILL.md files through an available loader. Do not load the catalog wholesale.
2. Before each operation, evaluate **the selected skills' reference routing conditions**, including any next-stage routing indexes. MUST read each triggered operational reference *before* dependent mutations, scripts, tests or external acquisitions. Treat its execution and safety requirements as part of the skill.
3. Resolve paths relative to that skill's owning directory. Load the selected Markdown file in full (or complete nontruncated pages). Follow secondary references only when their own task condition is met. Do not read unrelated historical/informative references.
4. Reuse an already loaded reference when its skill revision and scope are unchanged; re-read only when stale or modified. Keep a compact ledger of loaded skill, relative path and revision if available.
5. If a triggered reference cannot be read, STOP the operation that depends on it, report the exact path and read failure, and continue only independent safe work. Do not infer instructions from a title or a successful discovery response.

**Access contract:** Local OpenCode/other filesystem harnesses read `<skill directory>/references/<file>.md` using their normal authorized file reader. Through Unreal MCP, `AgentPluginToolset.ListCapabilities/GetCapabilities` exposes the shared skill's instructions and `sourceDirectory`; it does **not** embed references. Use the existing `FileSystemToolset.FileSystemToolset.ReadTextFile` with that directory plus the relative reference path and follow `nextCursor` if truncated. The engine-native `AgentSkillToolset.GetSkills` returns the native skill's `instructions` only; it is not an annex loader. Do not assume filesystem paths on a different client/host are interchangeable. Read-only file access is required, not a second MCP server.

**Deployment:** Windows `Publish-Skills.ps1` copies the complete `skills/` directory, including `references/`, into a physical library; client junctions link to it. `Test.ps1` fingerprints all files. A green local fixture proves copy/link integrity, not the freshness of a live user's deployment. Validate the actual installed revision and read a reference on demand in a fresh session.

Routing tables are executable task gates, not a request to load every link. A MUST read row becomes active only when its condition matches. On failure, mark the dependent operation BLOCKED; never silently downgrade MUST to optional.