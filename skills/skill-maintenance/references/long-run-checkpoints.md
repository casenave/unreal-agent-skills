# Bounded long-run checkpoints

Practical rules for multi-phase Unreal tasks that may hit tool-iteration caps.

## Reduce tool round-trips

- Batch independent reads into one editor script: counts by class, provenance
  folders/tags, transforms, mesh-component AABBs, material-slot scan, duplicates,
  overlaps and digest in a single return.
- Return compact JSON (counts, digest, failures) instead of full actor dumps; keep
  detailed data in a workspace file or project Saved folder and return its path.
- Reuse verified results instead of re-measuring them: do not rerun long gameplay
  or benchmark suites unless the change plausibly affects them. Mark inherited
  results as inherited with their source; mark new measurements as new.
- Use deterministic scripts for repetitive validation (PCG idempotence cycles,
  navmesh grid projection, path checks, material scans). One script that prints
  pass/fail per criterion beats many exploratory calls.

## Checkpoint after each phase

Record a short checkpoint containing:

- current level and PIE state (running/stopped, who started it);
- assets and packages modified and whether dirty packages were saved;
- generated actor counts per class, provenance summary, digest and navmesh summary;
- verified results from this phase versus inherited results;
- remaining tasks, blockers, open uncertainties;
- Git branch, commit and remote state when skills are edited.

## Protect state before interruption

- Save critical state (level/assets, backups of source assets/maps before
  destructive rebuilds) before experimenting. A backup copy of the map and
  Blueprint assets under the project Saved folder enabled a safe rebuild in one
  worked session.
- Stop only a PIE session you own when appropriate; verify its actual state (another session may remain active). Save only intended owned dirty packages before ending a phase.
- If interruption is likely, prioritize saving verified fixes, writing the
  checkpoint and leaving the project in a consistent state over starting new
  exploration.
- Report short, factual sections: what changed, what was verified by which
  evidence, what was not tested or blocked. Separate inherited evidence from new
  evidence in the final acceptance table.
- For parallel specialist sessions on one editor, use the `tools/c09_orchestration/` kit (`prepare_run.py` dry-run in temp, phased DAG, session group runner, instance/scope locks, persistent quarantine, immediate journals) and checkpoint after each barrier: record scope locks and shared writer-slot events, per-session costs deduplicated with max cumulative continuation cost and missing-cost flags, strict manifest/identity/asset/scope/external-readback evidence, unchanged source hashes and the single integrator's owned map. Resume only an explicit failure whose scope was not mutated **and** with an external reconciliation proof (dirty memory, workers absent, no operations in flight); reconcile interrupted groups per agent, never relaunch blindly. Budget checks are indicative, not hard caps; timeouts/ambiguous transport quarantine the instance/scope until reconciliation.
