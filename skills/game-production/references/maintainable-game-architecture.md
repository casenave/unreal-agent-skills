# Maintainable agentic game architecture

Apply these constraints from the first creation pass, not as cleanup after a prototype. They complement the ownership, reconciliation and validation rules in `unreal-mcp-workflow`, `procedural-layout` and `pcg-graph-composition`.

## Declarative sources and native boundaries

- Prefer declarative inputs consumed by native systems: exposed graph/component parameters, native interfaces, Blueprint components/dispatchers/events, Data Assets/Tables, tags, stored import pipelines and validated save structures. Avoid hidden manual exceptions and duplicated hard-coded placements.
- Expose meaningful parameters on the owning asset (seed, dimensions, asset list, margins, tags, palette, save version). Keep state ownership singular and use event/timer-driven updates instead of unnecessary Tick. Python orchestrates native calls and validation; it does not replace native PCG, gameplay, UI or persistence mechanisms.
- If a direct/manual exception is unavoidable, record its owner, reason and removal path; do not treat it as procedural generation.

## Compact per-game architecture inventory

Keep a short project-local inventory (outside shared skills) updated with each significant change. It should fit in one screen or small table:

- entry map/world and owned package allowlist;
- systems and owners: input bindings, quest/save schema and version, PCG graphs and exposed parameters, HUD/minimap, animation/ABP, navigation runtime mode;
- declarative sources and import pipelines, with provenance/license references;
- known limitations, untested criteria and next validation gate.

Link actual paths/IDs; never dump full asset trees, raw logs or private paths into shared skills. Record baseline hashes/dirty sets and preserve user saves before work; save only owned validated packages.

## Idempotent reconciliation and targeted tests

- Use dry-run/diff/digest before mutation and stable identities; patch only explicit scopes, re-read after partial failure and make reruns safe. Never patch generated output as the persistent fix.
- Choose the smallest test set that covers the changed contract: targeted readback/assertion, real input or validation_toolkit check, then save/reload when persistence is affected. Reuse existing probes and validation_toolkit.py; do not add wrappers without trace evidence and offline tests. Avoid replaying unaffected long suites.
- Separate observed facts, inherited evidence, recommendations and untested claims. Route work to the responsible specialist and keep the handoff compact (objective, state, changes, evidence, blockers/next action).

Observed T08.12e/f failures that motivate these rules: manual fence exceptions replaced by a spline graph, unpersisted spline point edits, stale PCG cache/raycast hits, legacy save state blocking completion, and repeated full-scene checks that grew context without adding evidence. This is a workflow recommendation informed by session traces, not a new runtime framework.
