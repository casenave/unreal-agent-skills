---
name: unreal-mcp-workflow
description: "Operate Unreal MCP reliably across local and remote clients: discover tools and skills, batch Python, preserve shared editor state, recover and verify."
---

# Reliable Unreal editor operations

**Mandatory asset-first gate:** before creating complex assets, use asset-discovery to search the project, local library/cache and relevant external catalogs. Prefer licensed reuse, adaptation and assembly. If no suitable asset exists, explain alternatives and obtain user approval before complex custom 3D modeling. Greybox and genuinely parametric geometry remain valid; label placeholders.

Use for live editor work, not general documentation questions. This is the common execution layer; load the relevant domain skill and native Unreal skill before specialized edits. Read only the references needed for the task. For multi-domain work use [skill routing](references/skill-routing.md); reuse loaded instructions and verified outputs, avoid recursive skill loading, and recheck stale state.

## Start and choose the surface

- Establish authorized scope, project, loaded map, Editor/PIE/Game worlds, ownership of active play sessions, dirty packages, engine version and required plugins. Inspect in read-only mode first. A cached catalog or connected proxy does not establish a working editor; confirm with a harmless live query.
- Discover common skills via the local loader or AgentPluginToolset ListCapabilities/GetCapabilities; use opaque capability IDs unchanged. Discover engine/project skills via AgentSkillToolset ListSkills/GetSkills. Use the installed registry for exact schemas; reuse verified contracts. Prefer native domain tools; use editor Python for computation and repeated native calls. Use C++ only when runtime functionality or unavailable bindings require it, and only with permission to change source/build.
- No assumed filesystem sharing: resolve paths on the host executing an operation. Never expose the editor endpoint to the Internet, reveal credentials, or bypass access controls.
- For Python, read the current tool's read_me, search_symbols/get_symbol/grep_stubs as applicable. Verify reflected bindings rather than translating C++ names mechanically. Read [Python and batching](references/python-batching.md).

## Plan, execute, prove

For substantial tasks use [autonomous execution](references/autonomous-execution.md). Continue authorized reversible work until acceptance or a genuine blocker; do not stop at a plan or successful tool call. Ask only for consequential unresolved decisions or required permissions.

1. Establish a success criterion and a readback for every important operation. Record starting state and ownership; isolate new work in a dedicated level/package when possible. Before bulk mutation establish a recovery point for the authorized scope; never save/discard unrelated dirty assets or stop another client's PIE.
2. Read Python batching before repeated work. For >5 actors/components batch in editor Python; no external per-item calls without a documented blocker. Return compact summaries and real images. Serialize dependent edits. Avoid huge responses and unbounded loops; prefer small resumable batches with a time budget and intermediate persisted manifest if authorized.
3. For writes use stable identity, preconditions, explicit ownership, exists checks, and re-read actual state before retrying. An empty successful response, a true status, or a compiled asset does not prove behavior. A timed-out write may have taken effect. Never rerun blind, delete by class alone, or undo across another client's changes.
4. Check actual package/class/graph/actor state, compilation diagnostics and runtime tests where applicable; save only the intended resources. Use visual-review for image delivery. If a necessary tool, plugin or permission is absent, give the precise limitation; do not invent API or results.

## MCP efficiency gate

Use [efficient MCP execution](references/efficient-mcp-execution.md): cache verified static schemas, batch native operations, return compact evidence and instrument repeated Python work. Audit normal session exports offline; do not spend inference credits on redundant benchmark runs. Never trade validation or native PCG semantics for fewer calls.

## Recovery and continuity

Consult known issues before retries; distinguish schema, transport, execution, compilation and ambiguous output. Retry independent reads at most twice with a changed diagnostic strategy; check current world, logs and registry after reconnect. Transient "slow task" errors or one failed health check are not crashes: confirm the editor process is alive (PID, responding) and re-run only the failed step before concluding worse (UE 5.9). Normalize tool-returned paths before prefixing a project root; a doubled slash hard-crashed the editor via a UObjectGlobals assert (UE 5.9). Do not restart the editor, terminate PIE, switch projects, or change configuration without authorization. If a native alternative exists, verify it first. Track a checkpoint: objective, world, version, attempted/completed operations, saved changes, measured outputs, PASS/FAIL/NOT TESTED/BLOCKED, exact next step. Re-establish the baseline after concurrent changes. See skill-maintenance for upstream contributions.

For significant reusable lessons, follow skill-maintenance.
