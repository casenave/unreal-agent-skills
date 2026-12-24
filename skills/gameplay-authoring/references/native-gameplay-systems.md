# Native gameplay systems: select the smallest suitable mechanism

Read the common [native authoring playbook](../../unreal-mcp-workflow/references/native-authoring-playbook.md) for registry/schema/transactions/evidence. This file maps *intent* to reusable asset boundaries; examples are not verified executable MCP contracts.

## Blueprint composition and graph editing

- Prefer an ActorComponent for behavior shared by several actors, Blueprint Interfaces for contract-driven messages across unrelated classes, event dispatchers for one-to-many notifications, functions/macros for repeated logic, and Data Assets/Tables for configuration. Avoid deep class hierarchies and one-off actor scripts.
- Connected UE 5.9 catalog: `BlueprintToolsets.BlueprintToolset` has ListGraphs, ListInterfaces, ListEventDispatchers, FindNodeReferences, GetNodeTypePins, AddInterface, graph/node/dispatcher operations, CompileBlueprint; `BlueprintToolsets.BlueprintDslToolset` has Read/Write. Inspect the actual DSL and type schemas before mutation.
- Read existing graph, identify preserved vs owned nodes/links, reconcile in place using stable references, compile, re-read graph and test a fresh instance. Use event-driven updates instead of Tick. Component ownership and defaults differ between class defaults and placed instances.

## AI: choosing and validating the system

- StateTree: hierarchical state and explicit transitions; use for orchestrated NPC behavior. Discover `state_tree_toolset.state_tree.StateTreeToolset`, inspect existing states/conditions/tasks first and verify transitions with controlled triggers. Do not claim a state is reachable merely because the asset compiles.
- Behavior Tree + Blackboard: branching decisions and task/service orchestration; use `AIModuleToolset.BehaviorTreeToolset` (blackboard key types/semantics must match the actual task). EQS: environmental scoring/selection; use `AIModuleToolset.EnvironmentQueryToolset`, confirm generator context and scores under real nav conditions.
- Navigation: verify navmesh, agent radius, projection and complete paths plus actual movement. Smart Objects: native reservations/interactions when available; verify registration, claim/release and gameplay availability using runtime evidence. Dedicated toolset support for Smart Objects or nav authoring was not established.
- Do not implement all AI systems for one NPC by default. Combine only where each has a clear responsibility and inspect existing project choices.

## Character controls, abilities and game state

- Enhanced Input: input actions + mapping contexts + trigger/modifier logic; test device and focus changes. Character Movement: prefer built-in movement/animation state to manually setting transforms. Abilities: adopt GAS only for genuine cooldown/cost/effect/tag interactions, otherwise favor components.
- Gameplay Tags: use stable semantic names, inspect existing tag sources and avoid stringly typed state. UE 5.9 catalog includes `GameplayTagsToolset.GameplayTagsToolset` and `GASToolsets.GameplayAbilityToolset`; creation tools do not establish end-to-end GAS integration. Verify ASC, ability grants, activation, predicted/server execution and effect cleanup when used.
- Data Assets: typed reusable configuration and soft references; Data Tables: records keyed by row + struct with validated schema. `EditorToolset.DataTableToolset` is exposed; validate row type, references and load path before use.
- SaveGame: version/identify serialized state and distinguish persistent state from transient actor IDs. Test save → teardown/reopen → load rather than same-session reads.
- Networking: define state authority, relevancy, ownership, replication notifications and RPC direction before writing gameplay graph. Test actual server/client instances; single-client PIE is insufficient.
- Physics/collision: make explicit channel/object-response matrix and verify overlaps, blocking, simulation and damage separately. Never silently change project-wide collision presets.

## Delivery acceptance

One representative asset with consistent class/component/graph readback, compile diagnostics and a player-visible behavior check suffices to establish the pattern. Runtime and network claims require owned-session evidence; no benchmark level needs modification.
