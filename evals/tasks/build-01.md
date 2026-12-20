---
id: BUILD-01
skill: packaging-deployment
status: proposed
---

# BUILD-01

## Prompt
Package an authorized scratch game for installed Windows target; launch the artifact and run smoke tests.

## Fixture and permission
Use an explicitly authorized isolated scratch project with the relevant plugin(s), known ground truth and reusable reset. Prepare fixture inputs and record their hashes/versions before comparing arms. Do not modify a shared production level. If prerequisites are absent mark BLOCKED.

## Required acceptance criteria
- BUILD-01.1: Build/cook/stage logs and actual artifact/size recorded.
- BUILD-01.2: Standalone process starts expected map and playable controls, core loop, retry, audio and assets verified.
- BUILD-01.3: No publication, no credentials or unlicensed assets, no debug-only hooks exposed in Shipping if applicable.

## Evidence
Record criterion-by-criterion results using the common protocol and template. No run has been performed for this migration.
