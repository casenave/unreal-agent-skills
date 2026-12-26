# C09 adaptive orchestration benchmark and limitations

Evidence labels: **observed** = measured in the local UE 5.9/OpenCode run; **offline-tested** = verified by repository unit tests without Unreal/network; **not tested** = no live proof. Secrets, personal paths, transcripts and private evidence stay outside this repository.

## Why C09 exists

C06, C07 and C08 established components but not an integrated multi-session delivery loop.

| Campaign | What worked (observed) | Limitations that carried into C09 |
|---|---|---|
| C06 | External filesystem locks and guarded retries in phase scripts; targeted fixture validation. | Phase fixtures, not independent parallel agent sessions on one editor; no live session/cost/overlap journal; not a cross-specialist level integration. |
| C07/C08 | 4 architectures, 6 saved/reloaded outposts, budget **0.0779 USD**, PIE smoke + captures, 1417 preexisting files unchanged. | All 6 maps were native duplicates of the T08_11 village; **0/6 cross-scope integrations** (specialist PCG/Art/HUD/MetaSound assets were never referenced/placed in the map); no real movement/quest completion test; writer caps only reached 2 in configuration B (C/D observed concurrency 1); D1_Gameplay timed out at 302 s due shell/here-string fragility; captures not semantically reviewed. |
| C08/C07 harness gaps | Wrapper lock/retry and session aggregation reused. | C06/C07 launchers had personal paths/hardcoded credentials and non-portable budgets; slow-task retries were too aggressive for normal transient errors; no manifest barrier or integrator ownership. |

## C09 design (frozen scope before dispatch)

- Scope `/Game/Benchmarks/C09/<runid>/` split into `World`, `Art`, `Gameplay`, `UIAudio`, `Integration`; one existing UE 5.9 on port 8000, no second editor and no new junctions.
- Frozen `manifest.json` with exact primary paths, contracts, coordinates (start `(-3000,0)`, place `(0,0)`, relic `(1500,1000)`, return to start), T08 read-only sources verified by grouped native discovery, and required result schema.
- Four fresh independent DeepSeek sessions dispatched simultaneously with autonomous prompts and scoped wrapper `ue.py`; shared wrapper enforces exclusive scope locks, port/global writer slots capped at **2**, static rejection of global saves/deletes and bounded retry only on explicit `Not run ... slow task ... made no changes` messages.
- DAG: preflight -> four agents in parallel -> manifest barrier -> single integrator owning `Integration/L_C09` -> independent validation.
- Integrator contract: flat compact 80x80 m terrain/floor, PlayerStart/pawn, placed PCG graph + generation, Art outpost, Quest/Relic/NPC, HUD binding to `SetQuestStage(int)`, ambience autoplay, lighting, targeted save, real PIE movement/overlap progression 0->1->2->3 (never direct state assignment), start/end captures, stop PIE, reload and revalidate.
- Budget checkpoint target 0.15 USD marginal; cost aggregation deduplicates by session id and adds supervisor delta once.

## Reusable capitalisation in this repo

- `tools/c09_orchestration/`: secret-free, path-portable helpers (`core.py`, `ue_lock_core.py`, `run_group.py`, `run_dag.py`, `integrity.py`, `gen_wrappers.py`, `snapshot_resources.py`), portable `examples/config.example.json`, `manifest.example.json`, `dag.example.json` and frozen prompt templates.
- `evals/test_c09_orchestration.py`: offline tests for DAG validation/readiness/cycles/limits, scope isolation and hash diff, exclusive scope locks, shared writer cap (2 concurrent reached, never exceeded), explicit-only retry, resume/reconciliation policy, static guard, wrapper generation and cost/overlap/writer-metric aggregation.
- Existing skills updated instead of creating a new skill: `unreal-mcp-workflow/references/autonomous-execution.md` and `skill-maintenance/references/long-run-checkpoints.md` now record wrapper-enforced multi-session coordination, manifest barriers, integrator ownership and reconciliation-before-retry.
- Offline suite command: `python -B -m unittest discover -s evals -p "test_*.py"`.

## C09 live result

Run `20261226T170626Z_c09` (UE 5.9, single existing editor PID 24552 on port 8000, no second editor, no new junctions, one existing project). **Observed verdict: PARTIAL** — integration works at runtime, but the HUD binding is not persisted in the level.

- **Sessions (5 unique, model `deepseek-v4.1-flash-fireworks-spot-flex#high`):** World `ses_d4cace301ffeel95QE40YQvfVD` (295 s, status OK, result PARTIAL), Art `ses_d4cace300ffeFRkxVdMs5Torgc`, Gameplay `ses_d4cace2feffel4LdrDDvJab7Xb`, UIAudio `ses_d4cace2eaffe8duhrTtGgjOah6` (continued once in the same session after timeout), Integrator `ses_d4ca482e1fferxsjP8PfyaK1gN` (two timeouts, then supervisor completion). All four producer sessions wrote valid `result.json` files and saved assets inside their scopes; Art/Gameplay/UIAudio hit the 420 s wall timeout around final response time, then UIAudio was reconciled/continued in the same session.
- **Manifest barrier:** PASS. Four manifests contain the seven required keys; primary assets exist/load on disk; 1437 preexisting hashes, Config/uproject and T08_11 map SHA-256 `2a1a361c...1bc5a02` unchanged; exactly **7 new files** in `/Game/Benchmarks/C09/20261226T170626Z_c09/` (`World/PCG_C09`, `Art/BP_C09_Outpost`, `Gameplay/BP_C09_Quest`, `Gameplay/BP_C09_Relic`, `UIAudio/WBP_C09_HUD`, `UIAudio/MS_C09_Ambience`, `Integration/L_C09`).
- **Wrapper/writers (observed):** 54 wrapper calls; shared cap **2 was actually reached** (`observed_max_concurrent_writers: 2`, never exceeded); 39 OK / 14 ERROR / 1 WRAPPER_ERROR; 1.103 s total lock wait; 7 extra retry attempts, 9 explicit slow-task no-mutation rejections. Two stale lock directories from killed timed-out wrappers (PIDs 42368 and 21520) were discovered during supervisor recovery; both owners were verified dead before explicit reconciliation/removal.
- **Integration:** `L_C09` is a native new level (no T08 actors copied). Floor `SM_Cube` scaled to centered bounds `[-4000,4000]^2`, top Z=0, BlockAll; PlayerStart `(-3000,0,100)`; `BP_C09_Outpost` at `(0,0,0)`; `BP_C09_Quest` at `(-3000,0,0)`; `BP_C09_Relic` at `(1500,1000,0)`; read-only NPC at `(-3300,-200,0)`; `AmbientSound` with `MS_C09_Ambience` at `(0,0,150)`, AutoActivate=true; `PCGVolume` graph `PCG_C09` at origin, generated via native `PCGEditorSubsystem.execute_graph_instance`: **4 ISM components / 217 instances**, **0 corridor/disk violations** (minimum disk distances 586.6/1446.9/595.2 cm for start/place/relic), persisted after reload. Map asset dependencies include World, Art, Gameplay Quest+Relic and UIAudio Ambience.
- **Real PIE evidence (supervisor recovery, native pawn movement/quest overlap events):** pawn `BP_T0811_PlayerCharacter_C` stands at `(-3000,0,112.2)`; QuestStage CDO initial 0; moving out to `(-3000,-800)` stays 0; overlapping start sets **1**; place stays **1**; relic overlap sets **2** and relic `bCollected=True`; return to start sets **3**, `bRelicCollected=True`. Runtime HUD instance `WBP_C09_HUD_C` (`AddToViewport(10)`) reflected text `initial` -> `Chercher la relique` -> `Retourner au depart` -> `Termine` when `SetQuestStage(current stage)` was called after each real overlap-driven transition. Ambient audio `is_playing=True`. Three captures (`start_stage01.png`, `relic_stage2.png`, `end_stage3.png`, 762-801 KB) were saved. PIE stopped, `L_C09` reloaded, 12 actors and 217 PCG instances revalidated, dirty packages/maps empty.
- **Partial / blockers:** HUD was instantiated and updated only by PIE Python instrumentation; the persisted `CreateWidget`/`AddToViewport`/`OnQuestStageChanged -> SetQuestStage` binding in a level or helper Blueprint was not authored. `WBP_C09_HUD` is therefore absent from saved `L_C09` dependencies. `BP_C09_Outpost` is a native Blueprint with 18 components/Box collision proxies, validated analytically (no lane-level PIE). World graph was authored/saved with seed 909 and exclusions but generation happened in integration. UIAudio `MS_C09_Ambience` is a native duplicate of `MS_T0810_AmbientWind` with verified `SW_T0810_Wind` dependency, not a newly composed MetaSound graph; actual audible quality was not listened to.
- **Timing/cost (observed snapshot in `results/metrics.json`):** preparation 112 s; dispatch+production 534 s; barrier 12 s; integration 1068 s (includes integrator timeouts and supervisor recovery); validation 315 s. Unique agent/session cost **0.104822 USD** (World 0.025077, Art 0.012071, Gameplay 0.021059, UIAudio 0.018257, Integrator 0.028358 — continuation costs counted once per session), supervisor delta **0.052710 USD** (final response cost excluded), marginal **0.157532 USD** — **above the indicative 0.15 USD checkpoint** by 0.0075 USD after recovery/validation; no further agent sessions were opened. Overlap: agent sessions overlapped heavily; wrapper writer concurrency reached 2.
- **Evidence location (private, outside repo):** `%TEMP%\C09_20261226T170626Z_c09\` with `manifest.json`, `dag.json`, `baseline/`, `sessions/`, `logs/`, `workdirs/`, `results/validation.json`, `results/metrics.json`, `results/integrator_final_result.json`, `results/integrator/supervisor_pie2.json` and the three PNG captures.

### C09 lessons for the existing skills

1. Wrapper-enforced writer caps and scope locks worked and were exercised at 2 concurrent writers, but a hard timeout that kills a wrapper shell can leave owned lock directories; recovery must verify owner PID death and reconcile logs/assets before resuming.
2. Producer agents can time out near the wall budget yet have already saved valid assets; the manifest barrier must read saved assets/results and decide retry only by mutation state, with same-session continuation when the scope was reconciled.
3. For native PCG in level integration, `PCGComponent.set_graph` plus `PCGEditorSubsystem.execute_graph_instance` executed the graph; protected `graph` property assignment fails. Level Blueprint DSL write on a new map failed asset loading; if a persisted HUD binding is required, budget a dedicated Integration helper Blueprint or plan the integration as PARTIAL.
4. Reusing existing T08 GameMode/pawn is acceptable for movement, but class loading inside PIE must be cached before `BeginPlay`; loading Blueprint generated classes during PIE returned null classes in this run.
5. Budget was exceeded only by the recovery/validation work needed after the integrator stalled; stop opening agent sessions once the indicative budget checkpoint is reached and finish with supervisor-side reconciliation or report PARTIAL.

## Limitations

- Offline tests do not prove live Blueprint, UMG, MetaSound, PCG generation or PIE behavior; only the live evidence listed above does.
- Wrapper enforcement depends on agent protocol compliance; direct MCP calls bypass it and must be checked in transcripts/logs.
- Post-task scope hash snapshots cannot detect a mutation that was restored before the snapshot; wrapper logs and native readback supplement them.
- Cost is the OpenCode-reported session cost plus supervisor delta at report time; final supervisor response cost is marginal and excluded from the observed snapshot.
- Visual/audio quality is not claimed from existence or state checks; only captured pixels and explicit runtime evidence are reported.
