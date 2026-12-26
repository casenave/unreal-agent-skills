# C09 adaptive orchestration benchmark and limitations

Evidence labels: **observed** = measured in the local UE 5.9/OpenCode runs; **offline-tested** = verified by repository unit tests without Unreal/network; **not tested** = no live proof. Secrets, personal paths, transcripts, session ids and private evidence stay outside this repository.

## Compact synthesis C01–C09R

| Campaign | Observed result | Limits / caveats |
|---|---|---|
| C01 | Multiple sessions coexist on one editor. | Coexistence only. |
| C02 | Concurrent reads work. | Read-only evidence. |
| C03 | Cooperative scripts pass. | Cooperative script protocol, not independent parallel writers. |
| C04 | 75k reads with no errors; logical clients 1/2/4/8 measured 2363/2954/3307/3842 calls/s. | Logical clients are not proof of independent connections. |
| C05.1 | 5 assets in 2.403 s = 2.08 assets/s. | Selection caveat. |
| C05.2/R | LLM barrier failed; R2 with two independent processes: 10 assets in 5.1647 s span, 4.6105 s overlap, 1.94 assets/s. | Barrier must not depend on an LLM. |
| C05.3 | 3/4 writers, 15 assets, late gate. | Late gate and prefix error. |
| C05.3R | 4/4 writers, 20 assets, 9.8714 s span, 8.0468 s overlap, 2.026 assets/s. | Prefix error corrected. |
| C05.4 | 8/8 writers, 40 assets, 22.9914 s span, 18.4399 s overlap, 1.7398 assets/s. | High-concurrency fixture. |
| Barrier protocol | READY/GO comes from an external deterministic script hashed before GO, never an LLM; separate skew samples at release, send and engine entry. | Not an engine-side late gate. |
| C05.5 | Two repetitions in orders 1,4,2,8 then 8,2,4,1; 150/150 MIC saved/reloaded in a fresh session; 300 validations, 0 errors; no editor restart. N=1/2/4/8 median mutation+save (write span) 2.085/2.483/2.220/2.062 assets/s; HTTP 0.496/0.602/0.538/0.531 assets/s; spans 2.400/4.028/9.130/19.537 s; variability 5.41/1.62/22.89/16.88 %. Two writers gave +19.1 % over mono on this fixture only. | Fixture-specific; write span is not a general speed guarantee. |
| C06R | 6/6 tests, 8 phases, 10 assets, 264 old files intact, distinct properties preserved, same-property last-writer nondeterminism allowed, same-path one created/one conflict, shared parent, locks serialized, reconciliation exercised. | Not atomic transactions. |
| C07/C08 | A (1 agent/1 UE/1 outpost) 313.148 s, 0.010484 USD; B (4/1/1) 90.129 s, 0.010481 USD; C (2/2/2) 287.123 s, 0.012495 USD; D (4/2/2) 384.012 s, 0.016939 USD. Extrapolated cycles 11.5/39.9/25.1/18.8 outposts/h excluding prep/validation; B 3.47x; C unit cost -40.4 %. 30/30 assets, 6/6 PIE smoke, 0/6 integration (T08 copies), 1417 hashes intact. Second UE startup 50.7 s and +4.3 GB RAM; VRAM 6348→8202→8470 MiB PIE; RTX 3080 10 GiB, Ryzen 3900X, 64 GB, no OOM. 13 junctions, 10 copies, 9.95MB. | D confounded by shell incident; physical isolation not guaranteed; 0/6 cross-scope integrations. |
| C07/C08 cost | Final supervisor 0.053382 + agents 0.050398 = 0.103780 USD; ~51 % supervisor. Earlier 0.0779 USD snapshot is not final. | Separate C05–C06R cumulative 0.470308485 USD; C07/C08 cumulative 0.574088485 USD. |
| C09 | Report marginal snapshot 0.157532 USD (supervisor delta 0.052710, final response excluded), later final 0.1719646875 USD. Initial verdict PARTIAL: runtime HUD updates were instrumentation-only and absent from saved `L_C09` dependency closure. | Snapshot vs final distinguished; no invented final response cost. |
| C09R | Targeted follow-up fixed persisted `Integration/BP_C09_HUDController`; fresh reloaded PIE with real Enhanced Input/overlap 0→1→2→3, live HUD text, SlateInspector captures, 217 PCG instances, 1445 files = 1437 preexisting + 8 allowed C09 files. Separate cost 0.0491767125 USD. Runtime verdict PASS. | Limits explicit: inherited T08 overlay remains; audio was not listened (`is_playing` is not audible quality); artistic quality not claimed. |

## Why C09 exists and design

C06, C07 and C08 established locks, writer caps and multi-session components but C07/C08 still produced T08 duplicates (0/6 cross-scope integrations) and had non-portable launchers. C09 froze exact paths, contracts, acceptance, prompts and DAG before dispatch: four producers in parallel (`World`, `Art`, `Gameplay`, `UIAudio`), a strict manifest barrier, one integrator owning only `Integration/L_C09` plus mandatory `BP_C09_HUDController`, and independent validation. One existing UE 5.9 editor on port 8000, writer concurrency cap 2 (validated, configurable up to 4 cognitive agents / 2 writers; not claimed universally optimal).

## Portable kit and honest scope

`tools/c09_orchestration/` holds the secret-free kit: `prepare_run.py` (config + manifest + templates → unique run id, absolute resolved config/manifest, rendered prompts without placeholders, workdirs, specs, wrappers, DAG, journal/baseline instructions, complete dry-run in temp), `run_dag.py`, `run_group.py`, `ue_lock_core.py`, `core.py`, `integrity.py`, `gen_wrappers.py`, `snapshot_resources.py`.

- The DAG is a minimal phased sequence with parallel groups and deterministic sorted dispatch/journal, not a general adaptive scheduler.
- The ChatGPT planner supplies DAG/contracts/acceptance/native prompts; the DeepSeek supervisor launches quickly via the kit without reinventing dispatch/locks/journal, keeps one integrator and avoids extra supervision cost.
- Skills route agents to `SKILL.md` or on-demand references only when needed (`unreal-mcp-workflow`, `gameplay-testing`, `ui-authoring`, `audio-authoring`, `pcg-playability`, `procedural-layout`, etc.); no extra framework or new skill.
- Safety boundaries: scope snapshots hash contents and fail closed on OSError/junctions/symlinks; locks are keyed by stable host/port/project instance independent of run/config, normalize physical/case aliases, prevent parent/child overlap, use unique owner token PID/process identity, keep stale locks for explicit reconciliation. Timeout/transport ambiguity quarantines the instance/scope until external reconciliation. Retry requires explicit failure, no scope mutation **and** an external proof of no dirty memory/workers/operations in flight; offline code cannot prove editor state. Static guards are best-effort only: dynamic writes and direct MCP bypass are not blocked. C08 junction sources are not write isolation; never write shared dependencies, prefer copies or enforced read-only. Manifest barriers refuse FAIL/BLOCKED/unknown/stale/PARTIAL-without-waiver, validate types, run/task/session identity, exact assets/scopes and require external exists/hash/load/compile readback; offline tests only validate the report contract.
- Budget precheck is indicative, not a hard cap. Costs deduplicate by session id with max cumulative continuation cost; missing costs are flagged. Logs separate start/acquire/release/HTTP; writer concurrency counts only half-open lease intervals (not wait, static rejects or HTTP engine overlap).

## Live C09 / C09R evidence

- **C09 initial run (observed):** 5 unique sessions, 54 wrapper calls, shared cap 2 actually reached and never exceeded (39 OK / 14 ERROR / 1 WRAPPER_ERROR; 1.103 s lock wait; 7 extra retry attempts; 9 explicit slow-task no-mutation rejections). 1437 preexisting hashes unchanged; 7 new C09 assets. `L_C09` native map with floor, PlayerStart, Art outpost, Quest/Relic, ambience, PCG volume (4 ISM / 217 instances, 0 corridor/disk violations). Timing snapshot: preparation 112 s, dispatch+production 534 s, barrier 12 s, integration 1068 s, validation 315 s. Unique agents 0.104822 USD; supervisor delta 0.052710 USD; marginal snapshot 0.157532 USD excluding final response; final reported cost 0.1719646875 USD. Initial blockers: HUD binding was instrumentation-only and `WBP_C09_HUD` absent from saved dependency closure; `MS_C09_Ambience` was a verified native duplicate of `MS_T0810_AmbientWind`; outpost validated analytically without lane PIE.
- **C09R targeted follow-up (observed):** created owned `Integration/BP_C09_HUDController` with BeginPlay `CreateWidget`, `AddToViewport(10)`, `BP_C09_Quest.OnQuestStageChanged` bound via `CreateDelegate`, initial `SetQuestStage(QuestStage)`, no Tick; compiled `BS_UP_TO_DATE`, saved helper and map targeted, reloaded transitive AssetRegistry closure reaches `WBP_C09_HUD` and four productions. Fresh PIE after reload: real Enhanced Input `IA_Move` Z/S adapted layout, continuous path samples no collision stall, real overlaps 0→1→2→3, live HUD widget text `initial`→`Chercher la relique`→`Retourner au depart`→`Termine`, never called `SetQuestStage` manually or injected state. `SceneCapture` omitted UI; `SlateInspectorToolset.Screenshot` captured real HUD stages 0/1/2/3. PCG used `PCGComponent.set_graph` + `PCGEditorSubsystem.execute_graph_instance`; classes cached before PIE; owned PIE stopped; dirty content/maps empty; 1445 files = 1437 preexisting + 8 allowed C09 files; 30 manifest source assets and T08 map hash unchanged. Separate C09R cost 0.0491767125 USD. **Runtime verdict PASS with explicit limits:** inherited T08 overlay remains; audio not listened; no artistic quality claim.
- **Private evidence location:** kept outside the repository (manifest, dag, baseline, sessions, logs, workdirs, validation, metrics, captures); no secrets or unnecessary session ids are published in docs.

## Offline verification and remaining limits

- Command: `python -B -m unittest discover -s evals -p "test_*.py"` plus skill/catalog validation and `git diff --check`.
- Tests cover malformed MCP/HTTP/SSE, nested errors, timeout quarantine, group nonzero/ambiguity, multi-scope interrupted reconciliation, missing snapshot/hash read failure, stale/wrong manifests, symlink/junction escape, overlapping/cross-campaign locks, half-open lease intervals, CLI dry-run from scratch and cost/C09R docs.
- Offline tests never prove live Unreal, Blueprint, UMG, MetaSound, PCG or PIE behavior; only the listed live C09/C09R evidence does. Wrapper caps depend on agent protocol compliance; direct MCP calls bypass static/wrapper checks. Post-task hash snapshots cannot detect mutate-then-restore. Interrupted sessions may have valid manifests and still require mutation/worker reconciliation. Visual/audio quality is not claimed from existence or state checks.

Post-audit hardening: the default writer lock pool is host/user-wide, incident-bound external proofs reject stale identities, and ambiguous operations quarantine the instance before lease release. Session history is retained independently of role result pointers. See the kit README for migration and reconciliation contracts. These are offline-tested changes, not additional live benchmark results.

## C10 — live qualification of the PR45 kit (2026-12-26)

**Observed, single run:** base 542e7bd (includes PR45 and 479547e), UE 5.9, DeepSeek V4.1 Flash Fireworks Spot Flex / high / build. The generated run, DAG, group runner and shared-pool wrappers were actually used. All 25 deployed skills were checked; the legacy deployment fingerprint was reconciled before production. The result was PASS (33/33 criteria), not a claim of optimal throughput or budget compliance.

| Measure | C10 result |
|---|---:|
| Unique worker sessions (plus supervisor) | 5 (4 specialists + 1 integrator) |
| Initial four-agent dispatch / simultaneous activity | 136.395 s / max 4 (all four overlap ~88.66 s) |
| Wrapper calls | 23 (17 OK, 4 QUARANTINED, 2 RECONCILIATION_REQUIRED) |
| Writer lease union / HTTP interval union | 41.928 s / 30.730 s |
| Observed writer concurrency / configured cap | 1 / 2 |
| Total lock wait / extra retries | 1.907 s / 0 |
| First integration dispatch / final validation | 482.031 s / 70.583 s |
| Supervisor busy-to-idle wall time (OpenCode) | 2582.014 s (~43 min) |
| Report phase window (later baseline) | 2136.623 s |
| Worker session costs (World / Art / Gameplay / UIAudio / Integration) | $0.011190675 / $0.0138244125 / $0.0167152875 / $0.0126366 / $0.02014425 |
| Worker subtotal / final supervisor session | $0.07451123 / $0.066316725 |
| Full campaign total (final supervisor + reported worker subtotal) | $0.140827955 |
| Report snapshot marginal total (later baseline, before final response) | $0.1207068 |
| Indicative budget | $0.10 (exceeded ~40.8% on full-session basis) |

Cost sources: final OpenCode supervisor status and reported worker cumulative costs (not independently re-queried). No double counting of continuations; snapshot excludes supervisor preparation before baseline and later report work. The initial barrier correctly refused four PARTIAL/BLOCKED manifests; independent readback and explicit same-session continuations yielded five PASS manifests. The integration first dispatch timed out at 480 s and resumed in the same session. Two real Gameplay script incidents were quarantined, with subsequent independent checks of dirty state, workers, leases and hashes before clearing. C10.4 non-group interruption was a controlled local exercise, not a live Unreal process kill; the two-campaign rejection used a synthetic marker in an isolated pool. Both are distinct from the real incidents.

Final native evidence: 8/8 assets validated (6 producer assets, new map and persisted Blueprint HUD controller); 215 PCG instances (seed 1010), zero exclusion/corridor violations; real Enhanced Input Z/S and overlap stages 0→1→2→3 after fresh PIE, four Slate captures, native BeginPlay widget/dispatcher binding without Tick or Python runtime. Native MetaSound was playing, not audibly or artistically evaluated. Reload retained the PCG and HUD controller; preexisting content, Config and uproject hashes unchanged; PIE stopped, dirty lists empty, no remaining worker, lease or quarantine. T08 GameMode/overlay reused. Private evidence: report.json, final_validation.json, validation_artifacts, group/DAG journals and recovery results under the C10 run root.

**Lessons for future campaigns (recommendations, not measured speedups):**
- Preserve generated launch specs and prepare role contracts/checklists before dispatch; include exact UE API recipes, prerequisites, explicit asset ownership, validation/readback and initial manifests. Do not equate group exit 0 with producer PASS.
- Four LLM sessions overlapped, but writer cap 2 was never exercised concurrently here. Do not infer game-thread parallelism, hardware scaling or a benefit of additional writers. Actual time under lease was small compared with campaign wall time; optimize preparation, integration and recovery first.
- Pre-provision one integration/HUD recipe with persisted dispatcher wiring, native PIE inputs and Slate proof. Give the integrator a bounded phase-aware deadline and continue its same session only after independent reconciliation. Avoid blind group restarts.
- Record budget from fresh supervisor session start, all unique worker costs and final supervisor completion, with explicit snapshot timestamps. Budget prechecks are not hard spend caps; reserve validation and incident reconciliation cost.
- UE 5.9 acknowledges notifications with HTTP 202/204 and an empty body; requests still require a valid RPC result. Optional isError success needs corroborating structuredContent; reject mismatches as ambiguous and retain nested-error checks. The live compatibility patch landed in 0e0e005 after C10; regression tests and corroboration are subsequent offline hardening, not a second live benchmark.
- Deployment fingerprints exclude generated Python bytecode but reject reparse points everywhere and preserve genuine edits. A legacy manifest can migrate if the old full or new useful hash matches its record, or the deployed useful tree exactly matches the clean source. Otherwise stop and reconcile manually; never reset the manifest blindly.

C09 + C09R and C10 differ in tasks, timing baselines and recovery exercises; do not claim a controlled speedup or general architectural optimum from this single run.
