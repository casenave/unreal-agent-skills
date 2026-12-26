# T08 web delivery closure and C01-C07 handoff

This note records the end of the T08 web-release work and the verified state to carry forward. It is a project evidence summary, not a new roadmap: no C01-C07 roadmap or scope definition exists in this repository (verified in `AGENTS.md`, `docs/`, `evals/` and skill routing; the project reports also recorded no dedicated roadmap file). No C-series scope, owner or schedule is invented here.

## T08 closure (observed scope)

Evidence comes from project-local reports/validation in `Saved/T08_11_PlayableVillage/` (`T0813_*`, `T0813b_*`, `T0814_*`), private exports/captures kept outside this repository, and the targeted skill/tool updates in the associated PR.

| Delivered | Verified state |
|---|---|
| Web Shipping package (UE 5.9 Wasm/WebGPU) | Full build 1476.2 s; incremental isolated rebuild 471.9 s; both Forward (`SP_WEBGPU_ES3_1`) and Deferred (`SP_WEBGPU_ES3_1_DEFERRED`) cooked; 0 build errors; `check_stage`, `webdoctor` and release scan passed (known stock-engine warning only). |
| Mobile WebGPU black sky fix | Native durable source map + Unlit `SkyAtmosphereViewLuminance + SkyAtmosphereLightDiskLuminance[0]` sky dome; Chrome sky near-black fraction 99.2%/99.1% before to 0% Forward/Deferred after; fixed-pose desktop before/after unchanged (~126/138/128 RGB). |
| Public GitHub Pages release | `https://casenave.github.io/medieval-village-demo/`, repository subpath, commit `bf3bb2f4d45318f3c838dfdddbb85b0ea729c316`; workflow run `51865287383` success; public `webdoctor` 27/27 with joined-container and decoded-wasm SHA-1 checks; Forward/Deferred Chrome smoke passed sequentially. |
| Integrity, licenses and rollback | `.gitattributes` binary handling, versioned cache keys, fresh-clone/public hash verification, release scan/provenance notices; rollback via normal `git revert` of the publish commit and workflow redeploy (no force push). |
| Capitalized lessons | Existing skills `packaging-deployment`, `gameplay-testing`, `visual-review` and `unreal-mcp-workflow` enriched with on-demand references; audit helper counts embedded shell non-zero exits; targeted eval definition updated. No new skill. |

## Known limits / NOT TESTED

- Browser quest, portal, chest and save/OPFS end-to-end flows were not retested in Chrome; PIE/user gameplay evidence is inherited separately. Audio is not instrumented.
- Firefox, Safari, mobile devices, packaged Windows desktop launch and cache upgrade/pruning from a pre-existing browser profile were not tested.
- Browser rAF samples are observational only; no controlled Shipping performance benchmark was run. No release tag was created.
- itch.io ZIP was prepared but not uploaded/published; no external publication occurred without permission.
- Skills/tool changes here are structurally tested; no new Unreal/live benchmark was run for this capitalization PR.

## C01-C07 handoff

- **Prerequisite:** an authorized C01-C07 roadmap/specification must be provided before any C-series scope is started; until then their status is undefined, not "not started" with assumed content.
- **Carry forward:** the validated web release/rollback state above, the native sky-dome source fix, reusable engine web tool paths/contracts (discover fresh on the executing host), and the open limits list.
- **Next safe actions:** review/merge this PR with maintainer authorization, verify the deployed skill revision in a fresh session, then consume the real C-series roadmap when available. Preserve all user saves/projects and never publish/upload without explicit permission.
