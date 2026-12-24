# Community production skills migration

Goal: retain 11 domain/workflow skills and introduce 9 complementary skills, without changing publication paths, scheduled synchronization, or MCP configuration. Baseline: main commit db26eb9eebf070bc9337596f604a96603afb0ef2. The new material is a first reviewable migration; no claim that proposed authoring recipes improve agent performance until evaluated.

| Phase | Deliverable | Review gate |
|---|---|---|
| 1 | source register, compatibility, scope/provenance rules | no unlicensed copied material; no new dependencies |
| 2 | unreal-mcp-workflow and common Python batching reference | native discovery/readback; bounded recovery |
| 3 | game-production and gameplay-authoring; existing gameplay/PCG/asset/art skills enriched | isolated playable mechanics, idempotence, inputs |
| 4 | Niagara, audio, UI, cinematic skills | compiled assets and actual visual/audio/runtime evidence |
| 5 | performance and packaging skills | repeated comparable measurements, standalone launch |
| 6 | evals task set and protocol | controlled comparative runs before/after; record actual results |

The 11 existing skill directories and all their auxiliary references are retained. The nine additions are unreal-mcp-workflow, game-production, gameplay-authoring, niagara-authoring, audio-authoring, ui-authoring, performance-profiling, packaging-deployment, cinematic-authoring. Load specialists on demand; do not install the community catalogs. Avoid hardcoding native skill counts; check live.

## Rollout and rollback

1. Review PR diff and structurally validate; run the live evaluations only on an explicitly authorized isolated scratch project, not the current shared level. Do not enable hosted CI without maintainer approval. Merge only with explicit maintainer authorization.
2. If installed, optional Windows sync fetches the configured deployment branch at its configured interval and publishes the skills tree if clean/managed. Check task status, sync-status.txt, current Git commit and Publish-Skills.ps1 -CheckOnly. Do not override local edits.
3. Fresh sessions: verify all shared IDs and read a new SKILL.md plus its linked reference in each harness, including remote MCP. Existing sessions may cache skills. Verify actual input and image transport separately. Keep bootstrap instructions concise; do not replace unrelated instructions.
4. If rollout fails, inspect the logs and fingerprint; never reset or overwrite a deployed checkout. Revert the relevant commit by normal reviewed PR on main, then allow ordinary synchronization. Preserve backups and investigate conflicts before deletion.

The migration PR includes the first complete documentation/workflow implementation, not target-tested gameplay/build artifacts. Run evals and refine individual recipes in subsequent PRs. No change to main until an authorized merge.
