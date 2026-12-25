# Autonomous execution loop

For substantial authorized tasks, work toward the requested outcome rather than stopping at a plan, first successful tool call or technical prototype.

1. Translate the brief into observable acceptance criteria: functional behavior, visual/audio quality, performance and delivery as relevant. Distinguish required criteria from optional polish. Record reasonable reversible assumptions; ask only when a consequential ambiguity cannot be resolved from existing context or inspection.
2. Inspect the current state and choose the smallest useful milestone. Discover available capabilities additively; use native tools, installed adapters and authorized providers as appropriate. Establish a recovery point before risky changes.
3. Execute a coherent scoped change, verify actual state and behavior, compare against the baseline and acceptance criteria. For artistic work inspect real captures and identify specific defects; for gameplay exercise real input and success/failure/retry paths. Do not equate compilation or tool acceptance with success.
4. Prioritize remaining defects by impact and dependency. Diagnose failures before retrying; change the strategy when evidence contradicts the hypothesis. Search for better licensed assets when fidelity is insufficient. Reuse verified results and retest affected criteria rather than restarting unrelated work.
5. Continue independently within authorized scope while meaningful progress is possible. Do not request approval for every reversible routine step or stop merely to report progress. Do not expand scope, purchase assets, publish, perform complex custom modeling, disrupt other sessions or change protected configuration without required authorization.
6. Stop when required criteria are evidenced, the user requests a stop, resources are exhausted, progress stalls despite materially different attempts, or a genuine permission/capability blocker prevents further useful work. Continue independent unblocked work when safe. Never claim completion for untested or failed criteria.

## Checkpoint and resume

At milestone boundaries record compactly: objective, acceptance criteria with PASS/FAIL/BLOCKED/NOT TESTED, current project/world and session ownership, owned changes and save state, evidence and its provenance, remaining defects, next executable action. Persist only in an authorized location when possible. Before interruption save only owned intended changes; stop only an owned session when appropriate. On resume inspect current state and reconcile concurrent changes before reusing prior evidence. See skill-maintenance's long-run checkpoint reference for batching and Git-specific details.

A correction budget is a resource bound, not a mandatory number of passes. Do not loop indefinitely or invent evidence. Report the delivered outcome, remaining limitations and exact next action if incomplete.

## Validation depth, timebox and handoff

Choose the cheapest validation level that can answer the current question; escalate explicitly when a change touches shared contracts, persistence or the milestone acceptance.

1. **Quick creative pass:** one bounded visible/feel scenario with fixed scene and camera. PASS = the intended visual/behavioral delta is observed and no obvious unintended change appears. It is not acceptance evidence and must not be quoted as full validation.
2. **Targeted technical pass:** only criteria affected by the change: live contract/signature check, compile/readback, state/geometry/path/save assertions, real input for changed interactions and the relevant `validation_toolkit` probe. PASS = every targeted assertion PASS with evidence, no scope drift and only owned packages dirty; save through the targeted gate if authorized.
3. **Full milestone recipe:** at milestones, before final save/delivery or after broad/shared changes: complete required playthrough with real input, save/reload/restart, non-regression, visual acceptance, audio when feasible and repeated performance windows. PASS = all required criteria including safety PASS; record inherited versus new evidence and untested limits separately.

**Diagnostic timebox and escalation:** if two materially different attempts (or a bounded 10–15 minute diagnostic window, scaled to task size) produce no new evidence, stop the loop. Record hypothesis, attempt outcomes, blocker and next safe action; isolate or revert unsafe attempts, then switch to a specialized session or ask the user only for a consequential decision/permission. Never repeat identical invalid probes or blindly retry uncertain writes.

**Specialized sessions and compact handoff:** give a specialist one bounded objective, acceptance criteria, owned paths/assets, baseline hashes/dirty/PIE ownership and verified/inherited results. Return a compact handoff (objective, current state, changes, evidence, limits, next action) instead of a transcript. Keep massive returns out of context: return counts, digests, bounded samples and a local path for full diagnostics; reuse loaded references unless stale/modified; batch independent operations; verify live signatures before repeated attempts (see [efficient MCP execution](efficient-mcp-execution.md)). See game-production's [maintainable architecture](../../game-production/references/maintainable-game-architecture.md) for per-game inventory rules.
