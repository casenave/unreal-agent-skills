# C09 adaptive orchestration helpers

Portable, secret-free helpers distilled from the C06 lock work and the C07/C08 multi-session benchmarks. They enforce coordination outside Unreal and outside the model prompt: exclusive package-scope locks, a shared writer cap, static rejection of global saves/deletes, bounded retries only on explicit no-mutation rejections, manifest barriers, one integrator and offline-testable metrics.

## Files

| File | Purpose |
|---|---|
| `core.py` | DAG validation/readiness, resume policy, scope/path isolation, hash diff, cross-process writer lease, metrics (unique costs, overlaps, phase timings, report schema). |
| `ue_lock_core.py` | Portable UE MCP write wrapper used by every agent `ue.py`; logs every attempt/wait; never contains host paths or credentials. |
| `run_group.py` | Adaptive OpenCode session group launcher; reads endpoint/model/password env from config; same bounded budget precheck as C07/C08. |
| `run_dag.py` | Minimal DAG runner: dispatches ready tasks, journals start/end/retry/block events, retries failed tasks only when their write scope was not mutated, stops for reconciliation otherwise. |
| `integrity.py` | Read-only project Content/Config/uproject hash snapshot and diff with allowed new-scope prefixes. |
| `gen_wrappers.py` | Renders one minimal `ue.py` per agent from a config and manifest. |
| `examples/` | Portable `config.example.json`, `manifest.example.json`, `dag.example.json`, and frozen agent prompts. |

## Quick dry run

```powershell
$env:C09_ROOT = "<scratch-run-root>"
$env:C09_PROJECT_CONTENT = "<ue-project>/Content"
$env:C09_UPROJECT = "<ue-project>/Project.uproject"
$env:OPENCODE_URL = "http://127.0.0.1:4096"
$env:OPENCODE_PASSWORD = "<from your secret store>"
python -m tools.c09_orchestration.run_dag --dag <dag.json> --config <config.json> --dry-run
python -B -m unittest evals.test_c09_orchestration -v
```

Credentials are read only from the environment variable named by `opencode.password_env`; nothing is written to logs. The wrapper talks only to the host/port supplied in config.

## Coordination contract

1. **Preflight:** hash all preexisting project files, run grouped read-only native asset discovery, freeze `manifest.json` with exact package paths, source object paths, contracts and evidence paths.
2. **Parallel producers:** launch fresh independent sessions simultaneously with disjoint write scopes (`World`, `Art`, `Gameplay`, `UIAudio`). Every Unreal write passes through its generated `ue.py`; the shared wrapper acquires an exclusive scope directory plus global/port writer-slot directories (max 2 writers on one port).
3. **Barrier:** require each saved `result.json` with keys `status, assets, dependencies, placement, bindings, tests, blockers`, plus exists/load/disk proof and unchanged source hashes. Missing/mutated/ambiguous results stop the DAG for reconciliation.
4. **Single integrator:** after the barrier, one short session owns only `Integration/L_C09`, references all four productions, saves targeted, runs real PIE progression, captures evidence, stops its own PIE and reloads.
5. **Validation:** independent read-only verification of references, PCG output, compiled Blueprints, HUD/audio runtime state, PIE event progression, reload and hashes.
6. **Retry rule:** retry only an explicit failure whose error says it made no changes **and** whose write scope is unmodified; otherwise mark `reconciliation_required`. The C09 wrapper additionally retries only the explicit `Not run: ... slow task ... made no changes` message, bounded to 3 attempts. Scope snapshots hash file contents (same-size rewrites are detected), interrupted `running` tasks are reconciled from saved snapshots before retry, command timeouts honor `timeout_s`/`limits.command_timeout_s`, and declarative barriers can enforce `manifest_required_keys`.

## Limits and known failure modes

- Offline tests cover DAG, locks, writer cap (two concurrent writers reached, never exceeded), isolation, same-size mutation, interrupted/timeout resume, manifest schema barriers, scope guard literals, resume policy, integrity diff, static guard and metric aggregation. They do **not** prove live Unreal, Blueprint, UMG, MetaSound or OpenCode API behavior.
- The wrapper cap is only as strong as agent compliance: direct MCP calls bypass it, so audits must check that all Unreal activity in transcripts went through `ue.py` and that wrapper logs exist.
- The static scope guard rejects literal `save_asset('/Game/...')` targets outside the declared scope and global save/delete tokens. Dynamic object saves such as `save_loaded_asset(obj)` cannot be resolved statically; wrapper logs and post-task hash snapshots remain required evidence.
- The scope hash diff only sees files after a task; a task that mutates and later restores a file cannot be detected by offline snapshots. Use wrapper logs and native readback for stronger evidence.
- Interrupted sessions can still write a valid result manifest before timeout; the barrier validates manifest keys but saved asset/disk/hash readback and scope reconciliation remain necessary.
- Blueprint/UMG/MetaSound authoring via editor Python is capability-dependent; if native schema/compile/instantiation is unsupported, the honest result is PARTIAL/FAIL, not a smoke test or T08 duplication.
- Windows filesystem semantics: locks use `mkdir` + `owner.json`; stale lock directories after a hard kill require explicit owner inspection and reconciliation, never blind deletion.
