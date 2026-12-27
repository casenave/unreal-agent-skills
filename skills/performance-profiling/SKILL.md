---
name: performance-profiling
description: "Measure and diagnose Unreal CPU/GPU frame time, hitches, memory, rendering and scalability with reproducible before/after runs."
---

# Performance profiling

## Workflow

Read unreal-mcp-workflow and gameplay-testing. Discover actual profiler, automation, native trim/measure and PCG/Niagara optimization skills as applicable. Obtain explicit budget and target hardware/build; if absent record a proposed comparison configuration, not a performance promise.

1. Establish a repeatable scene/route, camera, resolution, scalability settings, frame cap, renderer, build type, warmup and sampling window. Separate shader compile/stream-in cold start from steady state and record background workload. Editor/PIE overhead is not packaged performance.
2. Measure frame durations (median, P95/P99, maximum with sample count), CPU game/render thread and GPU time, memory and hitch evidence when supported. FPS may supplement but not replace frame time. Distinguish waits from actual work; choose native stat, Insights, CSV or GPU profiler as available, verifying tool contracts. Render diagnostic captures explain hypotheses but are not frame timing measurements. Reuse [compact profiling analysis](references/compact-analysis.md) for exported frame times.
3. When pre/post PIE frame times vary appreciably between repeated unmodified runs, label the delta INCONCLUSIVE. Repeat at controlled route/camera/start state, warmup and sampling windows; compare absolute distributions and variation against the claimed effect size. Do not select only the favorable run or claim a small optimization from noisy frame times. Identify the measured dominant cost; change one coherent feature (tick, streaming, material, shadows, geometry/instances, Niagara, audio etc.) in authorized scope. Do not disable critical functionality merely for a benchmark. Repeat the same route/settings, compare absolute and relative deltas, include variability and retain evidence.
4. Verify visual and gameplay acceptance after optimization; keep separate CPU/GPU and quality tradeoffs. If profiler/target build unavailable mark NOT TESTED; no fabricated numbers. Do not benchmark another session or change global rendering config without authorization.

For vegetation distance policies, use the routed reference; validate runtime settings and actual visual/performance outcome separately.

For significant reusable lessons, follow skill-maintenance.

## Conditional mandatory references

Only matching rows trigger a read; follow the shared unreal-mcp-workflow protocol.

| Task condition | Required reference |
|---|---|
| Before analyzing exported frame-time measurements, MUST read | [`references/compact-analysis.md`](references/compact-analysis.md) |
| Before tuning vegetation or decor distance rendering, animation thresholds or VRAM pressure, MUST read | [`references/vegetation-distance-rendering.md`](references/vegetation-distance-rendering.md) |
