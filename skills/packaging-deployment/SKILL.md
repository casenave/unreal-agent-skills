---
name: packaging-deployment
description: "Build, cook, stage and verify Unreal Windows standalone or supported web targets, diagnose packaging failures and protect release artifacts."
---

# Packaging and deployment

## Workflow

Read unreal-mcp-workflow, gameplay-testing and performance-profiling. Discover native build diagnosis, headless run, log triage and trim/delivery skills. Verify the installed UE build, toolchain, project target/plugin/platform support and authorized output folder before promising artifacts. A browser build requires an actually supported Wasm/WebGPU target/toolchain; editor rendering is not evidence that target exists.

- Check intended map/game mode, redirectors, references, required content, save data, inputs and runtime dependencies. Separate editor-only/test instrumentation from runtime/Shipping. Confirm test hooks can't be invoked in a shipping player build. Keep license notices, entitlements and redistribution constraints; never package prohibited source assets or secrets.
- Use supported Unreal build/cook/stage/package tooling (discover installed RunUAT/BuildCookRun or native operations and read their current help). Set explicit project, platform, configuration and isolated output. Do not alter unrelated global engine settings or launch a build that disrupts another editor. Logs, exit code and artifacts are separate checks. Inspect first root-cause error and correct only owned changes; do not mask validation errors.
- Verify artifact existence, launch outside the editor on target hardware, check startup/default map/menu, actual input, core loop, audio, save/retry and no missing assets. Compare representative captures and measured frame times; label renderer/platform differences. Record build configuration, package size, launch logs, reproducibility steps and failure details.
- For web, check browser capability, control/focus, memory, rendering/audio behavior and hosting headers if applicable; keep target-specific requirements scoped. No publication or upload without explicit permission. If packaging/run is unavailable state which stage remains untested. This is a proposed workflow, not evidence that a package has been built.

For significant reusable lessons, follow skill-maintenance.
