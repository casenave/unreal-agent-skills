---
id: PCG-01
skill: procedural-layout
status: proposed
---

# PCG-01

## Prompt
Generate a 6 by 6 centered grid with central four-cell exclusion, deterministic seed and owned population in a scratch map.

## Fixture and permission
Use an explicitly authorized isolated scratch project with the relevant plugin(s), known ground truth and reusable reset. Prepare fixture inputs and record their hashes/versions before comparing arms. Do not modify a shared production level. If prerequisites are absent mark BLOCKED.

## Required acceptance criteria
- PCG-01.1: 36 initial points and 32 remaining verified; no duplicate owned outputs.
- PCG-01.2: Three cleanup/generate cycles produce identical name-independent digest; no residual owned actors after cleanup.
- PCG-01.3: Save/reload preserves digest if requested, geometry has correct ground contact and material assignments.

## Evidence
Record criterion-by-criterion results using the common protocol and template. No run has been performed for this migration.
