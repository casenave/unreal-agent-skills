# Deployment sync and reconciliation

Use this reference for managed Windows deployments; other installations should apply the same separation of published skills and writable drafts.

## Diagnose

The scheduled UnrealAgentSkills-Sync task runs scripts/Sync.ps1 from the deployment checkout (for example C:\Repos\unreal-agent-skills). It verifies clean main and the configured canonical origin, fetches main, fast-forwards and invokes Publish-Skills.ps1. The latter stages verified ordinary files in UnrealAssetLibrary/skills and records the revision and tree fingerprint in %LOCALAPPDATA%\UnrealAgentSkills\deployed-skills.json. The fingerprint hashes sorted relative-path and SHA256 pairs. Any added, removed or changed file blocks publication, even if its content has already been reconciled upstream.

Inspect sync-status.txt, sync.log, the task action, Git HEAD and the manifest. Compare the deployed tree against the manifest revision, not just current main. Use git archive of that revision in a temporary directory and git diff --no-index; distinguish line-ending-only changes from substantive edits. A content comparison does not replace the byte-level fingerprint check. Access-denied errors during directory moves may indicate open handles; close only authorized sessions and retry.

## Keep learning separate from deployment

Harness background review can write through an external skill directory without an explicit interactive tool call. In one reported Hermes installation, background_review was associated with writes recorded in skills/.curator_ledger.jsonl; session_id can be correlated with state.db. Discover actual settings, paths and versions before relying on these diagnostics. Do not publish private logs. A December 2026 deployment was observed to contain two local changes to skill-maintenance while Git main was current; publication correctly refused. Attribution to Hermes remains to be confirmed from its ledger.

Treat such edits as drafts. Prefer a separate writable workspace for automated learning and a read-only published skill view for consumers, where supported. If isolation is unavailable, obtain maintainer approval before disabling automatic writes or changing harness configuration. Do not disable learning indiscriminately. Never let a curator write directly to the managed deployment.

## Reconcile and republish

1. Preserve the entire deployed tree and its original manifest outside the checkout and published directory. Inspect the diff against the recorded revision; identify all additions, deletions and edits.
2. In a separate worktree/clone or repository connector, reconcile useful changes against freshly fetched main. Preserve unique verified knowledge, review conflicts, validate and open a PR. Obtain maintainer-authorized merge. Never switch or edit the deployment checkout to prepare a PR.
3. Confirm that all local changes have been reconciled or explicitly approved for discard. Stop authorized writers and wait for any active sync to finish. Verify the backup and clean current main. Do not simply rewrite the manifest fingerprint to bless a dirty tree: this misrepresents the deployed revision and bypasses the protection.
4. For the existing Windows publisher, an explicit first-deployment migration can preserve the old physical directory while publishing main. With maintainer approval, temporarily disable the scheduled sync, preserve the original manifest by moving it to a unique backup path outside the published tree, then run scripts/Publish-Skills.ps1 -Install -Apply from clean main. The publisher preserves the previous directory on first migration. If publication fails, inspect state and restore the original manifest only if the original tree is still in place and unchanged; otherwise retain backups and reconcile manually. Re-enable the task after successful verification or safe recovery. This recovery procedure is proposed from script inspection, not yet tested on the affected host.
5. Run scripts/Publish-Skills.ps1 -CheckOnly and confirm the manifest revision equals HEAD. Run Sync.ps1 and inspect status; confirm the next scheduled run succeeds. Compare the complete deployed tree, including references. Start a fresh harness session or reload skills using its actual supported mechanism (for example Hermes skill_view where available). Existing context may retain old instructions.

Do not claim deployment success from a Git merge alone. Record verified outcomes and remaining gaps.