---
name: unreal-mcp-workflow
description: "Operate Unreal MCP reliably across local and remote clients: discover tools and skills, batch Python, preserve shared editor state, recover and verify."
---

# Reliable Unreal editor operations

**Asset-first:** search project/cache/catalog via asset-discovery. Prefer licensed reuse and assembly; request approval for complex custom 3D modeling. Greybox/parametric placeholders remain valid.

Use for live editor operations. Select the relevant domain skill and native skill; do not load unrelated skills. **MUST** follow [conditional reference-loading](references/conditional-reference-loading.md) before task-dependent mutations: evaluate selected SKILL.md routes, load only triggered references, reuse current reads, block dependent operations when a required reference cannot be read.

## Proportional execution (choose before planning)

FAST is the default for a bounded, reversible correction with known ownership and a testable outcome: target 1–5 minutes, preferably one batched read, one native edit batch, one scoped save and one affected-behavior test. No DAG, subagent, full-project hash inventory, repeated skill discovery or intermediate reports by default. Reuse verified schemas and prior diagnostics; return compact results inline. Use one script at most when practical; backups and necessary evidence are exceptions.

STANDARD: one producer, explicit scope, targeted recovery and compact final report for local work requiring adaptation (target 5–15 minutes). INDUSTRIAL: use full C09/C10 coordination for concurrent writers, broad changes or complex dependencies. Time targets are not permission to skip safety or validation. All modes preserve project identity, ownership, exclusive write coordination, scoped recovery/save, native-first behavior, and reconciliation after ambiguous writes. Escalate scope only on concrete risk or blocker.

Prefer direct deterministic execution by the supervisor. For guided delegation supply verified full object/package paths, node/component IDs, current and target values, exact supported calls or ready-to-run script, preconditions, expected readback and stop conditions. Do not make a small model rediscover the solution. Reuse existing scripts and evidence. Stop after two failed approaches or timebox expiry; report the precise blocker rather than loop. Do not launch a second reasoning orchestrator by default.

## Start and choose the surface

- Inspect authorized project, current world/PIE, ownership, dirty packages, version and plugins read-only. Confirm the editor is responsive with a harmless live query; catalogs alone prove nothing.
- Discover common skills via local loader or AgentPluginToolset ListCapabilities/GetCapabilities; engine skills via AgentSkillToolset ListSkills/GetSkills. Use live native tool schemas, not assumed API names. Batch supported calls in editor Python. Do not edit C++ without permission.
- Resolve file paths on the executing host; never assume shared disks or expose editor endpoints or secrets.

## Plan, execute, prove

For substantial or fresh-production tasks, follow autonomous execution to acceptance or a blocker.

1. Establish a success criterion and a readback for every important operation. Record starting state and ownership; isolate new work in a dedicated level/package when possible. Before bulk mutation establish a recovery point; never save/discard unrelated dirty assets or stop another client's PIE.
2. Load Python batching before repeated work. For >5 actors/components batch in editor Python; no external per-item calls without a documented blocker. Return compact summaries and real images. Serialize dependent edits. Avoid huge responses and unbounded loops; prefer small resumable batches with a time budget and intermediate persisted manifest if authorized.
3. For writes use stable identity, preconditions, explicit ownership, exists checks, and re-read actual state before retrying. A successful response or compilation does not prove behavior. A timed-out write may have taken effect. Never rerun blind, delete by class alone, or undo across another client's changes.
4. Read back assets, compilation and runtime; save only scoped resources. Use visual-review for image delivery. If a necessary tool, plugin or permission is absent, give the precise limitation; do not invent API or results.

## MCP efficiency gate

Follow the efficient MCP execution contract: cache verified schemas, batch native calls, instrument work and audit exports offline. Preserve validation and native semantics.

## Recovery and continuity

Classify schema, transport, execution and compile failures. Retry independent reads at most twice. On reconnect verify world, logs and registry; timeouts alone do not prove crash. Normalize paths (duplicate slashes crashed UE 5.9). Never restart, stop PIE, switch projects/config or undo another session without permission. Rebaseline concurrent changes; checkpoint scope, world, outcomes, evidence and next step.

For reusable lessons, follow skill-maintenance.

## Native-system authoring route

For high-level systems use native authoring. Prefer existing skills, UE 5.9 toolsets and engine templates. Reconcile graphs with reversible edits and narrow readbacks; never treat upstream C++ as an MCP schema.

## Conditional mandatory references

Only matching rows trigger reads.

| Task condition | Required reference |
|---|---|
| Before substantial or fresh-production tasks, MUST read | [`references/autonomous-execution.md`](references/autonomous-execution.md) |
| Before using compact tool contracts, MUST read | [`references/compact-tool-workflow.md`](references/compact-tool-workflow.md) |
| Before loading task-selected shared references, MUST read | [`references/conditional-reference-loading.md`](references/conditional-reference-loading.md) |
| Before batching or auditing MCP calls, MUST read | [`references/efficient-mcp-execution.md`](references/efficient-mcp-execution.md) |
| Before implementing unfamiliar complex native systems or replacing native UE behavior with custom code, MUST read | [`references/official-example-crosswalk.md`](references/official-example-crosswalk.md) |
| Before editing native systems/graphs, MUST read | [`references/native-authoring-playbook.md`](references/native-authoring-playbook.md) |
| Before batching operations in editor Python, MUST read | [`references/python-batching.md`](references/python-batching.md) |
| Before routing multi-domain tasks, MUST read | [`references/skill-routing.md`](references/skill-routing.md) |
