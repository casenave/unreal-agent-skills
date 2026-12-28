---
name: gameplay-testing
description: "Plan and execute bounded gameplay checks in PIE with native input and visual evidence."
---

# Gameplay testing
Inspect worlds and existing PIE state. Never stop or interfere with a user's session without explicit authorization. Discover actual input, PIE, capture and logging schemas.
- Define initial state, real action, expected state delta, timeout, failure and reset. Use an owned session, repeat from clean state and capture actual gameplay evidence. A direct state injection does not prove controls work.
- Mandatory layout-aware input initialization for playable scenes: verify movement using the active system keyboard layout or user-selected bindings and actual input mappings before testing; consult the detailed initialization procedure.
- Check geometry, collision, navigation, VFX and shared-session isolation where relevant. For interiors test doors, stairs and each floor with actual traversal; use runtime probes and traces to diagnose blockers.
- Do not treat editor state as PIE state; consult the applicable procedure for input, runtime probing or recording and version-specific constraints.
- Authorized test instrumentation must be narrowly scoped and inaccessible in Shipping. Record PASS/FAIL/BLOCKED/NOT TESTED with evidence; use repository evals for repeatable scenarios.
- For browser/WebGPU smoke tests, run one Chrome instance/profile at a time and record real focus/pointer-lock, input, pause/resume and visual evidence; distinguish fresh versus upgrade profiles and untested flows. See [browser smoke testing](references/browser-smoke-testing.md).


## Proportional regression

For FAST fixes, test the affected behavior and nearest plausible regression in one owned PIE session where practical; batch probes and report compact evidence inline. Do not replay the entire game or create per-probe files by default. For collision fixes, real input must demonstrate passage or blocking as appropriate; traces alone are insufficient. Verify persisted source/descriptors after regeneration or reload when relevant. Report untested behavior explicitly; never relax acceptance to meet a time target.

For significant reusable lessons, follow skill-maintenance.

## Conditional mandatory references

Only matching rows trigger a read; follow the shared unreal-mcp-workflow protocol.

| Task condition | Required reference |
|---|---|
| Before selecting a specialized PIE test procedure, MUST read | [`references/detailed-workflow.md`](references/detailed-workflow.md) |
| Before running a browser/WebGPU smoke test or validating a web build, MUST read | [`references/browser-smoke-testing.md`](references/browser-smoke-testing.md) |
| Before testing geometry/collision or visible player foot contact after a scene change, MUST read | [`references/geometry-regression.md`](references/geometry-regression.md) |
| Before building reproducible instrumented gameplay regression, MUST read | [`references/instrumented-regression.md`](references/instrumented-regression.md) |
| Before testing multi-storey interior movement or stairs, MUST read | [`references/interior-traversal.md`](references/interior-traversal.md) |
| Before probing live PIE state or runtime discrepancies, MUST read | [`references/runtime-probing.md`](references/runtime-probing.md) |
| Before initializing PIE sessions or testing keyboard/controller input, MUST read | [`references/session-and-input.md`](references/session-and-input.md) |
| Before running VFX isolation/playback tests, MUST read | [`references/vfx-testing.md`](references/vfx-testing.md) |
