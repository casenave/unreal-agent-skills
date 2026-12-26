# C09 portable orchestration kit

Secret-free, path-portable helpers distilled from C05–C09R. Coordination is enforced outside Unreal and outside the model prompt: normalized/physical scope locks on a stable host/port/project instance pool, shared writer caps, bounded explicit no-mutation retries, quarantine on ambiguous transport/protocol/nested errors, mutation-aware fail-closed resume with an external reconciliation proof, strict manifest barriers with external native readback, and offline-testable metrics.

## Files

| File | Purpose |
|---|---|
| `prepare_run.py` | Portable kit CLI: config + manifest + prompt templates → unique run id, absolute resolved config/manifest/DAG, workdirs, specs, rendered prompts without placeholders, wrappers, journal/baseline instructions; dry-run complete in temp, no secrets. |
| `core.py` | DAG validation (explicit `read_only` or `write_scope(s)`, agents, lock coverage), resume proof contract, path/junction-safe hashing, instance writer leases (half-open interval metrics), strict manifest/barrier validation, report schema. |
| `ue_lock_core.py` | Portable UE MCP write wrapper: fail-closed HTTP/JSON/SSE/result/isError/content/nested-error handling, quarantine markers, distinct start/acquire/release/HTTP logs, bounded slow-task retry keeping lease, no transport retry. |
| `run_group.py` | OpenCode session-group runner: explicit terminal success only, interrupt stop confirmation with deadline or `RECONCILIATION_REQUIRED`, no ambiguous prompt redispatch, immediate journals/per-session rows, unique max cumulative costs, missing-cost flags, nonzero exit on budget/failure/ambiguity, indicative precheck. |
| `run_dag.py` | Minimal phased DAG runner with parallel groups: explicit read-only/read-write scopes, pre-task hash snapshots, per-agent reconciliation (never blind group relaunch), session-id/cost persistence, strict declarative manifest barriers. Not a general adaptive scheduler. |
| `integrity.py` | Read-only project Content/Config/uproject hash snapshot/diff with allowed prefixes; rejects junction/symlink traversal and read errors. |
| `gen_wrappers.py` | Renders one `ue.py` per agent from config/manifest with project identity. |
| `snapshot_resources.py` | Portable stdlib host resource snapshot (no Unreal/network/secrets). |
| `examples/` | Portable config/manifest/DAG and frozen prompts including C09R HUD/PCG/PIE/input/capture/audio constraints. |

## Quick dry run

From the repository root (or anywhere with `PYTHONPATH=<repo>`):

```powershell
python -m tools.c09_orchestration.prepare_run `
  --config tools/c09_orchestration/examples/config.example.json `
  --manifest tools/c09_orchestration/examples/manifest.example.json `
  --templates tools/c09_orchestration/examples/prompts `
  --out <scratch-run-root> --run-id <RUN_ID> --dry-run
python -B -m unittest discover -s evals -p "test_*.py"
```

`run_dag` adds the repo root to child `PYTHONPATH` so module commands work from a scratch cwd. Credentials are read only from the environment variable named by `opencode.password_env`; generated files contain variable names, never secret values.

## Coordination contract

1. **Baseline before preparation:** snapshot preexisting project hashes and record supervisor session `id`/`cost` from before preparation (`baseline/supervisor_session_initial.json`). Budget precheck is indicative, not a hard cap.
2. **Planner/supervisor split:** ChatGPT planner supplies DAG/contracts/acceptance/native prompts; DeepSeek supervisor launches quickly with this deterministic kit (dispatch/locks/journal), avoids extra supervision cost, and keeps one integrator.
3. **Parallel producers:** fresh independent sessions, disjoint explicit write scopes, all Unreal writes through generated `ue.py`. Locks are keyed by stable host/port/project identity (shared across runs/configs), reject parent/child and case aliases, carry unique owner tokens (PID + process identity) and never auto-delete stale locks. Max 4 cognitive agents / 2 writers by default, configurable within validated bounds (not universal optimal).
4. **Strict barrier:** require identity fields (`run_id`, `task`/`agent`, `session_id`, `scope`), exact types/asset set/scopes, terminal PASS (PARTIAL only with explicit waiver), freshness, and external validation report with exists/hash/load/compile readback. Refuse FAIL/BLOCKED/unknown/stale. Offline tests validate the report contract, not Unreal.
5. **Single integrator:** owns only `Integration/L_C09` and mandatory persisted `Integration/BP_C09_HUDController` (BeginPlay CreateWidget/AddToViewport/CreateDelegate binding/initial SetQuestStage, no Tick). Fresh reloaded PIE, real Enhanced Input Z/S, continuous movement/overlap 0→1→2→3 without manual SetQuestStage/state injection, live HUD readback, SlateInspector HUD captures, `PCGComponent.set_graph` + `PCGEditorSubsystem.execute_graph_instance`, corridor/disk exclusions, classes cached before PIE, stop owned PIE, clean dirty, hashes. Audio `is_playing` is not audible quality; runtime PASS states limits (inherited T08 overlay, unlistened audio), never artistic quality.
6. **Retry/quarantine:** DAG retry only explicit failure + no mutation + external proof (`dirty_memory=false`, `workers_absent=true`, `operations_in_flight=false`, `external=true`, verifier/time). `running`/timeout without proof is `reconciliation_required`; interrupted group tasks reconcile per agent and never relaunch the whole group. Wrapper retries only explicit `isError=true` slow-task `made no changes` within a bounded deadline while keeping the lease; timeout/transport ambiguity quarantines the instance/scope until explicit proof reconciliation.

## Limits and honesty

- Offline tests do not prove live Unreal, Blueprint, UMG, MetaSound, PCG or PIE behavior.
- Static guard is best-effort only: dynamic saves and direct MCP calls bypass it; transcripts/logs/hashes remain required. C08 junction sources are not write isolation; never write shared deps, prefer copies/enforced read-only.
- Snapshot hashes cannot detect mutate-then-restore; OSError/junction/symlink snapshots fail closed.
- Logs separate start/acquire/release/HTTP; writer concurrency counts only half-open lease intervals, excluding wait, static rejects and HTTP engine duration.
- Blueprint/UMG/MetaSound authoring via editor Python is capability-dependent; honest result is FAIL/PARTIAL with waiver, not T08 duplication or smoke-only proof.

### Incident-bound reconciliation and durable session accounting

- The default writer pool is `core.shared_locks_root()` (host/user temp directory), not the campaign directory. All wrappers targeting a given editor must use the same pool, canonical project identity and endpoint. Separate OS users or hosts require a deliberately shared lock location or external coordinator.
- On ambiguous execution the wrapper writes an immutable quarantine marker before releasing its lease. The instance is blocked for subsequent writes, including queued writers that must recheck after acquiring the lease. Already-running writers cannot be retroactively stopped. Inspect all markers via `find_quarantine`; a clear requires `instance_key`, the exact sorted list of `marker_ids`, fresh timezone-aware `verified_utc`, and the existing external verifier assertions. Never delete markers manually.
- DAG proofs include `incident_id` from `results/dag_state.json` (new ID per dispatch), `task`, and for an agent its `agent` and actual `session_id`. Proof timestamps must follow incident start; legacy/unbound proofs are rejected. After an independent live reconciliation, rerun the DAG to retry a non-group task if its scope hashes are unchanged. Groups never redispatch automatically.
- Session history lives in `sessions/history/`; role-named JSON files are convenience pointers. The cost aggregator reads both and deduplicates by session ID. An existing role cannot be relaunched implicitly; explicitly reconcile or continue the existing OpenCode session rather than overwrite its accounting. A missing cost for a distinct session stays missing.
- Filesystem locks and proof contracts are cooperative, not a transactional sandbox. A process killed during a call, or a disk failure preventing marker persistence, still requires external reconciliation. Do not mix legacy run-local lock pools with the new shared pool while a campaign is active.

### C10 qualification lessons

See [C10 measured results and limits](../../docs/c09-adaptive-orchestration.md#c10--live-qualification-of-the-pr45-kit-2026-12-26). Before dispatch, prefill role contracts with asset ownership, known native API recipes, verification and manifest evidence. Read each role's actual session ID from its session record, not from a guessed ID or title; a successful group process is not a successful manifest barrier. Do not redispatch blocked groups; reconcile and continue only affected existing sessions. Reserve time and budget for the integration, independent readback and cleanup phases. Report complete supervisor and unique worker costs after completion; a mid-run baseline or snapshot is not the full campaign charge. Writer lease, HTTP and LLM session overlap remain separate measures.
