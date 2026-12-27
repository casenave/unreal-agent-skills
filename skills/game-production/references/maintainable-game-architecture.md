# Maintainable agentic game architecture

Apply these constraints from the first creation pass, not as cleanup after a prototype. They complement ownership, reconciliation and validation rules in `unreal-mcp-workflow`, `procedural-layout` and `pcg-graph-composition`.

## Declarative sources and native boundaries

- Prefer declarative inputs consumed by native systems: exposed graph/component parameters, native interfaces, Blueprint components/dispatchers/events, Data Assets/Tables, tags, stored import pipelines and validated save structures. Avoid hidden manual exceptions and duplicated hard-coded placements.
- Expose meaningful parameters on the owning asset (seed, dimensions, asset list, margins, tags, palette, save version). Keep state ownership singular and use event/timer-driven updates instead of unnecessary Tick. Python orchestrates native calls and validation; it does not replace native PCG, gameplay, UI or persistence mechanisms.
- If a manual exception is unavoidable, record its owner, reason and removal path; do not treat it as procedural generation.

## Compact per-game inventory

Keep a short project-local inventory (outside shared skills) updated with each significant change; one screen or a small table is enough:

- entry map/world and owned package allowlist;
- systems and owners: input bindings, quest/save schema and version, PCG graphs and exposed parameters, HUD/minimap, animation/ABP, navigation runtime mode;
- declarative sources and import pipelines with provenance/license references;
- known limitations, untested criteria and next validation gate.

Link actual paths/IDs; never dump full asset trees, raw logs or private paths into shared skills. Record baseline hashes/dirty sets and preserve user saves; save only owned validated packages.

## Idempotent changes and targeted validation

- Use dry-run/diff/digest before mutation and stable identities; patch only explicit scopes, re-read after partial failure and make reruns safe. Never patch generated output as the persistent fix.
- Test only the changed contract: targeted readback/assertion, real input or existing `validation_toolkit` check, then save/reload if persistence is affected. Reuse existing probes and avoid replaying unaffected long suites; keep evidence compact and route handoff details to `unreal-mcp-workflow`.
- Separate observed facts, inherited evidence, recommendations and untested claims; route work to the responsible specialist instead of duplicating instructions.

Observed T08.12e/f failures motivating these rules: manual fence exceptions, unpersisted spline edits, stale PCG cache/raycast hits, legacy save deadlock, and repeated full-scene checks adding context without evidence. Workflow recommendation, not a runtime framework or measured gain.

## Artistic scale-out gate (proposed after T09)

For open-world production separate validated greybox/gameplay, reference-camera manifest, representative art pilot, and rollout. A user-approved image-to-image bible can be created from saved greybox views once spatial structure is stable; maintain correspondence to each camera. Use art-iteration and visual-review to rank remaining differences and preserve the best visible checkpoint. Do not authorize kilometer-scale deployment based on producer asset counts, technical tests or a weak pilot. Independently validate the agreed pilot visual target, core movement/interaction non-regression and representative performance constraints; only then parameterize and deploy reusable native systems. A technically playable pilot in T09 still had a large user-identified artistic gap, so this is a proposed preventive workflow, not evidence that the final target was reached.
