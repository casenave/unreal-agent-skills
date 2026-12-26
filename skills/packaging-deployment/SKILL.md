---
name: packaging-deployment
description: "Build, cook, stage and verify Unreal Windows standalone or supported web targets, diagnose packaging failures and protect release artifacts."
---

# Packaging and deployment

## Workflow

Read unreal-mcp-workflow, gameplay-testing and performance-profiling. Discover native build diagnosis, headless run, log triage and trim/delivery skills. Verify the installed UE build, toolchain, project target/plugin/platform support and authorized output folder before promising artifacts. A browser build requires an actually supported Wasm/WebGPU target/toolchain; editor rendering is not evidence that target exists.

- Check intended map/game mode, redirectors, references, required content, save data, inputs and runtime dependencies. Separate editor-only/test instrumentation from runtime/Shipping. Confirm test hooks can't be invoked in a shipping player build. Keep license notices, entitlements and redistribution constraints; never package prohibited source assets or secrets.
- Use supported Unreal build/cook/stage/package tooling (discover installed RunUAT/BuildCookRun or native operations and read their current help). Set explicit project, platform, configuration and isolated output. Do not alter unrelated global engine settings or launch a build that disrupts another editor. Logs, exit code and artifacts are separate checks. Inspect first root-cause error and correct only owned changes; do not mask validation errors.
- Probe the host toolchain before promising artifacts (observed 2026-12-20, UE 5.9): a host without the Windows SDK fails `BuildCookRun -build` with `OtherCompilationError / Unable to find valid SDK(s) for Win64`; retrying without `-build` then fails earlier in `TargetReceipt.Read` when the project was never built on that host (no editor binary). Detect both conditions up front and report standalone packaging BLOCKED with the two log excerpts instead of burning long cook attempts; editor-side PIE measurements remain the perf evidence in that case.
- For PCG/material packaging readiness, inspect ISM/HISM material usage requirements and persisted usage flags before cook/package; check material compilation and Map Check warnings. Map Check or editor rendering can automatically enable a usage flag in memory and dirty a shared material without an explicit authoring step; an in-memory True flag does not prove disk persistence. Correct through owned material/graph duplicates rather than protected shared assets, and validate actual packaged rendering when available.
- Verify artifact existence, launch outside the editor on target hardware, check startup/default map/menu, actual input, core loop, audio, save/retry and no missing assets. Compare representative captures and measured frame times; label renderer/platform differences. Record build configuration, package size, launch logs, reproducibility steps and failure details.
- For web, check browser capability, control/focus, memory, rendering/audio behavior and hosting headers if applicable; keep target-specific requirements scoped. No publication or upload without explicit permission. If packaging/run is unavailable state which stage remains untested. This is a proposed workflow, not evidence that a package has been built.
- For Web/Wasm/WebGPU shipping, isolate project/archive and reuse the existing engine web pipeline and build caches; measured phase timings, mobile-web sky/background parity, real browser validation and untested dev-speed options are in [web shipping build](references/web-shipping-build.md). For subpath hosting, service-worker isolation, container splitting, hash integrity and rollback, read [web Pages release](references/web-pages-release.md). Never report a launched build as validated.

For significant reusable lessons, follow skill-maintenance.

## Conditional mandatory references

Only matching rows trigger a read; follow the shared unreal-mcp-workflow protocol.

| Task condition | Required reference |
|---|---|
| Before building, staging, serving or debugging a Web/Wasm/WebGPU package, MUST read | [`references/web-shipping-build.md`](references/web-shipping-build.md) |
| Before publishing or rolling back a Web/Wasm build on GitHub Pages or another subpath host, MUST read | [`references/web-pages-release.md`](references/web-pages-release.md) |
