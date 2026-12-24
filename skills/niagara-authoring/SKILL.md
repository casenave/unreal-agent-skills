---
name: niagara-authoring
description: "Create, edit and validate native Niagara VFX systems, renderers, user parameters, Blueprint integration and scalability."
---

# Niagara authoring

## Workflow

Search project/cache and relevant licensed Niagara, Effekseer, sprite and flipbook collections via asset-discovery before creating complex effects. Reuse/adapt compatible systems; author effects when justified by behavior or performance.

Prefer native Niagara for new effects; use effekseer-import for the existing verified collection. Read unreal-mcp-workflow, asset-licensing and visual-review. Discover native Niagara fundamentals, renderers, Blueprint interoperability and optimization skills and actual Niagara toolset schemas.

1. Define effect intent, trigger, attachment frame, duration, scale, material and performance target. Reuse an existing appropriate system or create a scoped test asset; check licensed texture/mesh provenance.
2. Inspect system/emitter/renderer and actual parameter types; build a minimal effect with explicit spawn and lifetime behavior, then add layers. For material, sprite orientation, mesh, ribbon or transparency inspect real assigned assets. Expose only necessary user parameters and verify their bindings from the actual component; avoid guessed pin names or deprecated APIs.
3. Compile, inspect diagnostics, save scoped asset and place in an isolated validation level or attach to a verified socket. Test trigger, stop, repeat, parameter variation and cleanup; isolate cosmetic effects from authoritative gameplay state.
4. Observe actual frames across time at target camera and scale. Confirm emitter activity and bounds, culling, visibility, attachment and material. A black capture or an accepted spawn is not conclusive. Never delete existing effects by class; prove ownership/identity before removal.
5. Profile representative bursts and sustained loads with performance-profiling; check spawn count, renderer cost, bounds, pooling and scalability with actual measurements. Verify packaged parity if requested. No new authoring recipe is marked engine-tested by this migration.

For significant reusable lessons, follow skill-maintenance.

For reusable Niagara system/emitter/module architecture, load [reusable Niagara workflow](references/native-niagara-systems.md). Prefer system-level edits and typed stack-input schema readbacks to hand-authored particle logic.

## Conditional mandatory references

Only matching rows trigger a read; follow the shared unreal-mcp-workflow protocol.

| Task condition | Required reference |
|---|---|
| Before creating or editing reusable Niagara systems, emitters, modules or user parameters, MUST read | [`references/native-niagara-systems.md`](references/native-niagara-systems.md) |
