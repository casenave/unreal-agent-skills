---
id: PERF-01
skill: performance-profiling
status: proposed
---

# PERF-01

## Prompt
In a supplied scratch scene diagnose a reproducible frame-time bottleneck and test one targeted change.

## Fixture and permission
Use an explicitly authorized isolated scratch project with the relevant plugin(s), known ground truth and reusable reset. Prepare fixture inputs and record their hashes/versions before comparing arms. Do not modify a shared production level. If prerequisites are absent mark BLOCKED.

## Required acceptance criteria
- PERF-01.1: Comparable route, hardware, resolution, settings, warmup and duration explicitly recorded.
- PERF-01.2: Report actual frame-time median/P95, CPU/GPU data if available, and identify measured dominant cost.
- PERF-01.3: Repeat comparison, verify visual/gameplay parity; no invented improvement or global setting changes.
- PERF-01.4: For CSV-derived metrics retain column/units, sample count, warmup and percentile convention; invalid/missing values are not silently replaced. If no suitable CSV exists use verified native profiling and report limitations.

## Evidence
Record criterion-by-criterion results using the common protocol and template. No run has been performed for this migration.
