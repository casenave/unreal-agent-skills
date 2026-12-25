# Autonomous execution loop

For substantial authorized tasks, work toward the requested outcome rather than stopping at a plan, first successful tool call or technical prototype.

1. Translate the brief into observable acceptance criteria: functional behavior, visual/audio quality, performance and delivery as relevant. Distinguish required criteria from optional polish. Record reasonable reversible assumptions; ask only when a consequential ambiguity cannot be resolved from existing context or inspection.
2. Inspect the current state and choose the smallest useful milestone. Discover available capabilities additively; use native tools, installed adapters and authorized providers as appropriate. Establish a recovery point before risky changes.
3. Execute a coherent scoped change, verify actual state and behavior, compare against the baseline and acceptance criteria. For artistic work inspect real captures and identify specific defects; for gameplay exercise real input and success/failure/retry paths. Do not equate compilation or tool acceptance with success.
4. Prioritize remaining defects by impact and dependency. Diagnose failures before retrying; change the strategy when evidence contradicts the hypothesis. Search for better licensed assets when fidelity is insufficient. Reuse verified results and retest affected criteria rather than restarting unrelated work.
5. Continue independently within authorized scope while meaningful progress is possible. Do not request approval for every reversible routine step or stop merely to report progress. Do not expand scope, purchase assets, publish, perform complex custom modeling, disrupt other sessions or change protected configuration without required authorization.
6. Stop when required criteria are evidenced, the user requests a stop, resources are exhausted, progress stalls despite materially different attempts, or a genuine permission/capability blocker prevents further useful work. Continue independent unblocked work when safe. Never claim completion for untested or failed criteria.

## Checkpoint and resume

At milestone boundaries use the compact checkpoint below. Persist only in an authorized location; before interruption save only owned intended changes, stop only owned PIE when appropriate, and on resume reconcile concurrent changes before reusing prior evidence. See skill-maintenance's long-run checkpoint reference for batching and Git details. A correction budget is a resource bound, not a mandatory number of passes; report delivered outcome, limitations and exact next action if incomplete.

## Validation depth, timebox and handoff

Choose the cheapest validation level that answers the current question; escalate when a change touches shared contracts, persistence or milestone acceptance. Preserve safety checks, ownership, native-first behavior and scoped saves at every level.

1. **Quick creative pass:** one bounded visible/feel iteration with fixed scene/camera. PASS = intended delta observed, no obvious unintended change. Not acceptance evidence.
2. **Targeted technical pass:** only affected criteria: live contract/signature check, compile/readback, state/geometry/path/save assertions, real input for changed interactions and the relevant `validation_toolkit` probe. PASS = all targeted assertions PASS with evidence, no scope drift and only owned packages dirty; save through the targeted gate if authorized.
3. **Full milestone recipe:** at milestones, before final save/delivery or after broad/shared changes: required playthrough with real input, save/reload/restart, non-regression, visual acceptance, audio when feasible and repeated performance windows. Separate inherited versus new evidence and untested limits.

**Diagnostic timebox:** stop when two materially different attempts or a bounded diagnostic window (indicatively 10–15 minutes, scaled to task size) add no new evidence. Record hypothesis, attempts, blocker and next safe action; isolate/revert unsafe attempts; switch to a specialist session or ask only consequential decisions/permissions. Never repeat invalid probes or blindly retry uncertain writes.

**Context mastery:** use harness-reported context usage, remaining window and cost when available; otherwise checkpoint at phase boundaries. Thresholds are indicative, adapted to window and cost, not hard limits: plan a compact checkpoint around half the effective window, or earlier if cost/latency rises or output stalls progress, so the next bounded change plus proof still fits. Cut bulk outputs/re-reads first: return counts, digests, bounded samples and an authorized local path for full diagnostics; reuse loaded references unless stale/modified; batch independent reads/assertions. Trigger handoff at a coherent boundary when remaining context cannot hold the next bounded change plus proof, cost outpaces progress, or a specialist session is safer. Invoke harness compaction only if supported, with the same summary; never assume compaction exists or rely on automatic compaction.

**Compact handoff/checkpoint:** objective; state (project/world, session/PIE ownership, dirty/saved packages, branch); owned changes; evidence (new vs inherited, PASS/FAIL/BLOCKED/NOT TESTED, hashes/paths); blockers; next action; loaded-reference revisions. Return this instead of a transcript. See [efficient MCP execution](efficient-mcp-execution.md) for session observations/validation_toolkit batching, and game-production's [maintainable architecture](../../game-production/references/maintainable-game-architecture.md) for game inventory.
