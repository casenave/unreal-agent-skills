---
name: game-production
description: "Turn a game brief into an original playable vertical slice using Unreal: plan, build, playtest, iterate art and feel, and deliver evidence."
---

# Game production loop

Inventory visual, animation, audio, VFX and UI needs before production. Run asset-discovery for each complex asset category; shortlist licensed matches, integrate and verify them in-engine. Repeat discovery during polish when quality is insufficient. Obtain approval before complex custom 3D modeling.

Load unreal-mcp-workflow, then use its skill-routing guide for the next milestone only. Carry verified asset IDs, state contracts, evidence and unresolved criteria forward; route failures to the responsible specialist and retest affected behavior. Preserve the existing project's engine, art direction, scope, saves and assets. For a new game choose an original premise; do not recreate protected game assets or levels. Clarify only decisions that genuinely block progress. Identify the player's verb, goal, stakes, feedback, retry loop, target platform and performance budget; document assumptions and acceptance criteria.

## Fast correction route

For an existing game with a localized defect, use unreal-mcp-workflow FAST rather than restarting the milestone production loop. Reuse the last verified state and diagnose only the affected objects; preserve unrelated art/gameplay. Optimize elapsed time to a validated result, not token price alone. Delegate only when direct execution is unsuitable, with an executable contract. No industrial artifacts or broad regression suite unless scope/risk requires them.

## Fresh-production provenance

For a new standalone game or from-scratch evaluation, default to a dedicated project (or isolated namespace with an explicit dependency allowlist). Reuse skills, orchestration, native systems, official templates and approved licensed generic assets; do not reuse, duplicate, migrate or indirectly reference game-specific maps, Blueprints, GameModes, characters or gameplay artifacts from previous projects/benchmarks without explicit user approval. Existing-game extensions may reuse that game's own assets. Asset-first discovery does not override this boundary. Record allowed source roots and provenance before production; unknown provenance is a blocker for reuse. Before milestone acceptance, apply the dependency gate in unreal-mcp-workflow. Report exceptions explicitly; never claim from-scratch success with unapproved dependencies.

## From brief to playable

1. Build a small vertical slice with the core mechanic, a readable route, a start and end condition and a retry/restart. Use a dedicated test level, an explicit player scale, and asset-first discovery. No decorative work conceals a broken loop.
2. Play the actual slice using gameplay-testing, including positive, failure and retry paths; check input, camera, collision, nav and outcome state. Prefer real game input and measurable readback to a simulated outcome; respect the active system keyboard layout and preserve existing bindings.
3. Improve one coherent issue per pass: responsiveness, anticipation and feedback, clarity, difficulty curve, camera motion, VFX/audio, composition, or pacing. Compare using fixed scenarios and captures, not generated mockups. Treat invisible effects, unreadable prompts and excessive delay as test failures, not aesthetic success.
4. For larger worlds validate a representative art pilot against the approved concept before scale-out. Polish with art-iteration, ui-authoring, audio-authoring and niagara-authoring where needed; record a baseline and repeat checks after changes. Measure performance separately in a representative route.
5. Save scoped artifacts, test standalone/packaged build when authorized and feasible; distinguish playable prototype, vertical slice and production-ready delivery. No publishing or paid acquisition without permission.

Default to a bounded initial slice and choose a correction budget based on scope, available resources, user preferences and observed progress. A pass is a real attempted change plus replay, not an arbitrary number of tool calls. Continue if useful and authorized; stop on lack of progress or resources with a resumable checkpoint. Where a low-cost producer stalls on a required native-system defect, use the diagnostic timebox and specialist handoff in [autonomous execution](../unreal-mcp-workflow/references/autonomous-execution.md); carry the verified correction back to the production workflow. For longer projects break milestones into independently verifiable pieces. Keep evidence of actual gameplay, unresolved problems and next actions. Apply unreal-mcp-workflow's autonomous execution loop: track acceptance per milestone, prioritize remaining defects, continue unblocked work and distinguish verified completion from partial delivery.

For significant reusable lessons, follow skill-maintenance.

## Conditional mandatory references

Only matching rows trigger reads.

| Task condition | Required reference |
|---|---|
| Before starting/extending a slice or creating its architecture inventory, MUST read | [`references/maintainable-game-architecture.md`](references/maintainable-game-architecture.md) |
