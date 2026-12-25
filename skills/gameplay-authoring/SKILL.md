---
name: gameplay-authoring
description: "Author Blueprint, AI, StateTree, GAS, Mass, networking, Chaos physics, destruction and vehicles; implement input, interactions and collision."
---

# Gameplay authoring

## Workflow

For characters, weapons, vehicles, equipment and animations, search project/cache/catalogs via asset-discovery before fabricating assets. Reuse compatible licensed assets and adapt rigs/collision as needed. Obtain approval before complex custom 3D modeling.

Read unreal-mcp-workflow and gameplay-testing. Inspect existing gameplay framework, controller/pawn, game mode, component and interface patterns; use native BlueprintBasicsSkill and Blueprint DSL schema discovered in the live registry. Prefer existing systems and explicit state ownership. Do not redesign unrelated architecture.

- Define a contract: initiator, owner of state, input/event, conditions, effect, feedback, cooldown/reset, fail case, persistence and networking expectations. Separate cosmetic feedback from game state. Do not introduce GAS, replication or new systems when simple components suffice; if multiplayer is requested, validate authority, RPC and replication in the real target modes.
- For a Blueprint inspect parent, variables, component templates, graph and actual node signatures. Use native read/find-node/schema/write/edit where supported; never invent pins, blindly replace graphs, or confuse asset class defaults with runtime instance overrides. Compile, inspect warnings/errors, save only intended assets, spawn a fresh instance and check its actual behavior.
- For runtime code verify exact engine API and module/plugin dependencies; preserve reflected ownership and lifetime, avoid polling when event/timer patterns suffice. Do not inject C++ into a Blueprint-only project without authorization; compile the appropriate target and check runtime behavior. Do not assume Live Coding supports structural reflection changes.
- Enhanced Input: inspect actual mapping contexts and action modifiers. Preserve user bindings; new projects use layout-aware movement bindings and support the input devices and actions appropriate to the target game. Collision: specify object channel, query/physics behavior, overlap/block response, source and target; test blocking and non-blocking paths. For navigation discover relevant toolsets, verify actual projected positions and complete paths, then test a pawn following the path. Do not infer traversability from bounds alone.
- For a mechanic test success, denial, repeat, restart and (if relevant) save/reload; confirm changed state not just log/visual effect. Add test-only probes only if authorized; guard them from Shipping and preserve ordinary player behavior. Use gameplay-testing for PIE ownership and reproducibility. No new procedure in this skill is certified on the target until tested.

For significant reusable lessons, follow skill-maintenance.

## High-level native mechanics

For reusable Blueprint components, interfaces, dispatchers and graph reconciliation; StateTree/Behavior Tree/EQS; GAS/tags; Enhanced Input; data assets, persistence and networking, load [native gameplay recipes](references/native-gameplay-systems.md) selectively. Keep shared discovery, safety, batching and readback policies in unreal-mcp-workflow.

For data-oriented crowds requiring Mass Entity, load [Mass composition](references/native-mass-entity.md) on demand; ordinary gameplay does not require Mass.

## Conditional mandatory references

Only matching rows trigger a read; follow the shared unreal-mcp-workflow protocol. Do not load unrelated references.

| Task condition | Required reference |
|---|---|
| Before editing reusable Blueprint graphs, AI, GAS, tags, input, data assets, persistence or networking, MUST read | [`references/native-gameplay-systems.md`](references/native-gameplay-systems.md) |
| Before implementing Chaos rigid bodies, constraints, fracture, Geometry Collections, destruction or vehicles, MUST read | [`references/native-chaos-vehicles.md`](references/native-chaos-vehicles.md) |
| Before authoring Mass entities, fragments, traits, processors or crowds, MUST read | [`references/native-mass-entity.md`](references/native-mass-entity.md) |
| Before implementing or fixing quest progression, legacy SaveGame migration, dynamic minimap markers or moving-NPC interaction, MUST read | [`references/quest-save-resilience.md`](references/quest-save-resilience.md) |
