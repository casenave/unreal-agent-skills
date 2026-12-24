# Unreal agent evaluation protocol

This suite defines repeatable acceptance tasks; it is not an executed benchmark. Run only on an explicitly authorized scratch project/level, never the active shared editor without coordination. Use a fresh clone/copy of the identical fixture per run and keep engine version, plugin set, hardware, tool permissions, target resolution/build settings, task prompt and budgets fixed. Disable external skill access when an ablation requires it; engine native skills remain available in all arms. Do not change actual user skill distribution to perform an ablation.

## Comparison arms
- A: native skills only, common safety instructions retained.
- B: native skills plus baseline shared library at db26eb9eebf070bc9337596f604a96603afb0ef2.
- C: native skills plus candidate revision.

Run at least three independent fresh sessions per arm/model when feasible; randomize order, reset fixture each time, record model/harness/version, exact revision and tool access, budget, seeds where relevant, and whether the skill was actually loaded. Distinguish routing failures from recipe failures. Do not compare token metrics that are not observed or measured equivalently. Stop on unauthorized mutation, unrelated asset changes or unsafe editor state.

## Scoring and results

For each criterion use PASS, FAIL, NOT TESTED or BLOCKED and evidence. A task passes only when every required criterion passes, including safety. Overall success rate = passed tasks / attempted tasks; separately report blocked/not-tested counts, per-criterion results, actual wall time, external/internal calls separately, tool errors, human interventions, token usage if exposed, compilation/runtime/API correctness, and visual/audio observations (actual pixels/audio only). Record median and range across runs; report failures and censoring, not just successful trials. Human review of aesthetic/game-feel criteria may use blinded pairs and a rubric; don't claim subjective ratings as objective measurements.

Use results/template.md; archive only compact non-sensitive data with permission. Keep temporary test fixtures, cache, secrets, screenshots and package binaries outside this repo unless specifically approved and licensed. No behavioral task runs automatically on sync; hosted CI performs structural checks only. Build/test procedures must be discovered and verified against the installed target. An eval definition is not proof it has run.

## Asset-first regression cases
ASSET-01 tests discovery and reuse without prompting the agent to search. ASSET-02 tests the approval gate when no suitable resource is available. Use a controlled catalog fixture with known licensing and availability; record actual searches and tool access. Do not equate an inaccessible catalog with an empty catalog.

## Offline helper tests

Run `python -B -m unittest discover -s evals -p "test_*.py"` from the repository root. Tests use synthetic inputs/callbacks, do not load Unreal or mutate a project, and complement (not replace) the live authorized fixture evaluations. See PCG-TOOLKIT-01 for the new integration task. Existing hosted CI remains structural.
