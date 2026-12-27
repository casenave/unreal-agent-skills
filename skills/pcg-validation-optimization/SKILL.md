---
name: pcg-validation-optimization
description: "Validate procedural Unreal output and measure comparable generation, visual quality, collision and performance."
---

# pcg-validation-optimization

Read procedural-layout, visual-review, gameplay-testing and performance-profiling. Use independent owned benchmark levels and record engine version, graph revision, seed, bounds, parameters and hardware.
- Measure wall-clock generation separately from authoring time, MCP calls, errors, human interventions and runtime frame cost. Inspect execution messages and generated counts/transforms; verify exclusions and geometry, not only tool success.
- Regenerate twice with identical inputs and check deterministic output and cleanup. Capture comparable aerial/player views when authorized. Verify collision and traversal separately. For distance-dependent water occlusion, follow the [Landscape / Water diagnostics](../pcg-world-generation/references/landscape-water-integration.md) before tuning LOD; profile any retained local quality increase separately.
- Optimize the dominant cost (e.g. dense tile instancing or detailed building grammar) with controlled variants. Preserve quality requirements and compare like-for-like. Do not label debug extrusion a quality-equivalent optimization.
- Save and verify dirty state; reconcile ambiguous writes before retrying. Record blocked or unrun tests.
Evidence: a city baseline took 79.7 s with two generation errors; a debug extrusion variant took 11.45 s without reported errors. This is not a valid quality-equivalent speedup. Forest exclusion tests passed center-position checks; visual and collision acceptance were incomplete. Native Windows and WASM performance require separate measurement.

- Use the [reusable validation toolbox](references/validation-toolkit.md) for compact collision/BVH, seam, overlap, support, multi-seed, PIE movement and targeted-save checks. Verify callback contracts, batch bounded tests, retain restoration and actual runtime evidence.

Record completed generation, validation and targeted save counts separately from attempted calls using the [MCP efficiency protocol](../unreal-mcp-workflow/references/efficient-mcp-execution.md). A counter is not proof of acceptance: retain actual collision, visual and persistence evidence.

For significant reusable lessons, follow skill-maintenance.

## Conditional mandatory references

Only matching rows trigger a read; follow the shared unreal-mcp-workflow protocol.

| Task condition | Required reference |
|---|---|
| Before using compact collision, BVH, seam, regeneration or PIE probes, MUST read | [`references/validation-toolkit.md`](references/validation-toolkit.md) |
