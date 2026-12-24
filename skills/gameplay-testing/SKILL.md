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

## On-demand references
Use the [procedure index](references/detailed-workflow.md) to load only the files needed before acting.

- For repeated behavior-only movement checks, use the validation-toolkit reference in pcg-validation-optimization: exact owned PIE world, real per-tick movement, grounded samples, timeout/stall checks and return crossing. Test actual input mappings separately.

For significant reusable lessons, follow skill-maintenance.
