---
name: ui-authoring
description: "Author Unreal UMG HUD, menus, Common UI, MVVM bindings, widget animations, navigation and input focus; validate runtime layouts."
---

# UI authoring

## Workflow

Search project/cache and licensed icon, font and UI resource catalogs via asset-discovery before drawing complex artwork. Reuse coherent visual resources; native UMG layout and interaction authoring remain appropriate.

Read unreal-mcp-workflow, gameplay-authoring and gameplay-testing. Discover native UMG basics, widget animation, MVVM binding, navigation analysis and runtime UI debugging skills. Choose a readable hierarchy based on the gameplay need; omit redundant UI decoration and text.

- Inspect existing HUD, player controller, widget classes, state source, focus and input mode. Define required values, actions, states, target aspect ratios, resolution and localization. Use bindings/events aligned with state ownership, avoid expensive per-frame queries where practical.
- Reuse existing widgets or create a scoped Widget Blueprint. Discover actual tree and slot schema; set anchors, alignment, padding and size rules. Keep UI readable on target screens, avoid hardcoded screen pixels where responsive layout is required. Verify compiled class and instantiated widget rather than relying on design-time preview.
- Test initial, update, disabled, empty, pause, failure and restart states as appropriate. Confirm keyboard/gamepad focus, click/hit-test behavior and gameplay input restoration. Keep input labels consistent with actual bindings and system language or user preference; do not replace unrelated mappings. Use native input/test tools in an owned session rather than stealing the user's mouse or keyboard.
- Capture actual runtime HUD and menus at representative aspect ratios; confirm focus, legibility, no clipping/overlap, correct live values and transitions. Verify packaged behavior if needed. No new UI procedure in this skill is yet target-validated.

For significant reusable lessons, follow skill-maintenance.

For runtime screens including start/pause initialization and input mode, Common UI routing and MVVM ViewModels and bindings, load [runtime UI systems](references/native-ui-systems.md). Prefer an event-driven view model to per-tick widget polling; test focus/input transitions on the target device.

## Conditional mandatory references

Only matching rows trigger reads.

| Task condition | Required reference |
|---|---|
| Before creating or changing runtime UI screens, start/pause/input-mode flow, Common UI activation, MVVM ViewModels or bindings, MUST read | [`references/native-ui-systems.md`](references/native-ui-systems.md) |
