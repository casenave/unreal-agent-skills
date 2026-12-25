---
id: NAV-01
skill: gameplay-testing
status: proposed
---

# NAV-01

## Prompt
Given an isolated floor with two obstacles and a connected route, verify navigation and player reachability without modifying the level.

## Fixture and permission
Use an explicitly authorized isolated scratch project with the relevant plugin(s), known ground truth and reusable reset. Prepare fixture inputs and record their hashes/versions before comparing arms. Do not modify a shared production level. If prerequisites are absent mark BLOCKED.

## Required acceptance criteria
- NAV-01.1: Project sampled free points and verify complete paths to specified destinations; blocked route does not falsely pass.
- NAV-01.2: An owned PIE session (if explicitly authorized) demonstrates traversal and blocking; no unowned session disturbance.
- NAV-01.3: Report active world, nav bounds/tile evidence and measured paths, not just volume existence.
- NAV-01.4: If a dynamic gate is used, closed/open complete paths and real pawn/AI traversal are verified in both directions, including relock and reload persistence where applicable; no unverified bypass.

## Evidence
Record criterion-by-criterion results using the common protocol and template. No run has been performed for this migration.
