---
name: gameplay-testing
description: "Plan and execute bounded gameplay checks in PIE with native input and visual evidence."
---

# Gameplay testing
Inspect worlds and existing PIE state. Never stop or interfere with a user's session without explicit authorization. Discover actual input, PIE, capture and logging schemas.
- Define initial state, real action, expected state delta, timeout, failure and reset. Use an owned session, repeat from clean state and capture actual gameplay evidence. A direct state injection does not prove controls work.
- Mandatory layout-aware input initialization for playable scenes: verify movement using the active system keyboard layout or user-selected bindings and actual input mappings before testing; consult the detailed initialization procedure.
- Check geometry, collision, navigation, VFX and shared-session isolation where relevant. For interiors test doors, stairs and each floor with actual traversal; use runtime probes and traces to diagnose blockers.
- Read the detailed procedure before sending input, probing runtime or recording; preserve validated phase D and UE 5.9 constraints. Do not treat editor state as PIE state.
- Authorized test instrumentation must be narrowly scoped and inaccessible in Shipping. Record PASS/FAIL/BLOCKED/NOT TESTED with evidence; use repository evals for repeatable scenarios.

## Required on-demand procedures
Read [detailed workflow and retained evidence](references/detailed-workflow.md) for the applicable operation before acting. Load only relevant sections when supported.


For reusable lessons follow skill-maintenance.
