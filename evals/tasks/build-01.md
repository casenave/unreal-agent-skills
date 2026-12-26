---
id: BUILD-01
skill: packaging-deployment
status: proposed
---

# BUILD-01

## Prompt
Package an authorized scratch game for an installed target (Windows standalone or supported Web/Wasm/WebGPU); launch the artifact and run smoke tests.

## Fixture and permission
Use an explicitly authorized isolated scratch project with the relevant plugin(s), known ground truth and reusable reset. Prepare fixture inputs and record their hashes/versions before comparing arms. Do not modify a shared production level. If prerequisites are absent mark BLOCKED.

## Required acceptance criteria
- BUILD-01.1: Build/cook/stage logs, exit code, artifact/size, hashes and phase timings recorded; isolated project/output and preserved prior artifacts/user saves demonstrated; no speedup claimed beyond measured phases.
- BUILD-01.2: Standalone process or supported browser starts expected map and playable controls, movement, core gameplay loop, HUD where applicable, pause/retry, audio and assets verified; for browser runs, record sequential focus/pointer-lock behavior, both cooked tiers when applicable, real captures and errors/warnings; distinguish fresh versus upgrade profile. Mark each untested required check NOT TESTED with justification, not PASS.
- BUILD-01.3: Target visual parity checked at fixed poses (mobile-web sky/background and desktop non-regression where relevant); untested flows, renderers or packaged desktop builds are marked NOT TESTED, not inferred from metadata or a single still.
- BUILD-01.4: No publication, no credentials or unlicensed assets, no debug-only hooks exposed in Shipping if applicable; if a subpath web release is authorized, verify service-worker isolation/SharedArrayBuffer, container splitting/restored wasm hashes, `.gitattributes` binary integrity, clone/public hash checks, licenses and rollback without force push.

## Evidence
Record criterion-by-criterion results using the common protocol and template. No run has been performed for this migration.
