# Native authoring playbook (UE 5.9)

Use this as a short routing and evidence contract, not a second copy of the workflow skill. Source: direct read-only inspection of connected UE 5.9 MCP catalog on 2026-12-24; **tool presence is confirmed, authoring behavior is not**. The project-specific native skills remain the first source for detailed recipes; describe precise input schemas only when a call is needed.

0. Before complex native system implementation or a Python/C++ substitute, MUST consult [official example crosswalk](official-example-crosswalk.md) and task-matched engine templates/examples. Skip for routine edits.
1. Choose system: Blueprint composition rather than per-instance scripting; StateTree/BT/EQS for agent behavior; AnimBlueprint for locomotion; Material/MaterialFunction and instances for looks; Niagara for effects; GAS for ability state; UMG/MVVM for presentation. Check asset-discovery and reuse before creating anything.
2. Check authoritative toolset/skill and engine version. Discover relevant tool names, then the **current** schema; keep a compact schema cache for the session. Native reflection is the contract, not the C++ 5.8 examples from Quod Soler or APIs of another MCP implementation. Distinguish toolset-qualified discovery identifiers (`Toolset.Tool`) from invocation names (`toolset_name` + bare `tool_name` for MCP `call_tool`; editor Python's internal `call_tool('Toolset.Tool', ...)` accepts the qualified form). Before batching many calls with a newly discovered contract, validate one representative read-only call (argument format, reference format, response semantics); do not repeat the same invalid contract across assets. After a schema error, invalidate only affected contracts; stop dependent operations when a shared prerequisite fails.
3. Inspect the intended asset and dependencies, ownership, graph/stack layout, and warnings; establish an explicit scoped asset manifest and readback. Separate game-state authority from cosmetic effects.
4. Compose reusable data-driven assets, using stable node identities. Prefer complete batch-level graph DSL writes (whole functions/events) when available, otherwise incremental typed edits; create missing function graphs/events before writing bodies. Preserve outside-of-scope nodes and links. Read back conditional branches (`else`/`elif`) and pure-getter ordering, not just compilation. Do not retry an uncertain write without readback; use small transactions and compile only after coherent mutations.
5. Compile and read back the edited artifact, then confirm gameplay/visual behavior in an owned session before claiming it works. Save only authorized assets after verification; do not touch benchmark maps. Track exact owned package paths: newly authored assets may not appear in AssetRegistry enumeration (`get_assets_by_path`/`list_assets`) until explicitly saved; save the owned paths, verify dirty packages/maps are empty and files exist, then reload to verify persistence (T08.8). For less certain APIs, start with a disposable asset—not a benchmark—and avoid exhaustive tests.

## Verified *catalog* routing (not runtime validation)

| Domain | Connected UE 5.9 toolset (discovered in this session) | Owned skill |
| --- | --- | --- |
| Blueprint graphs, functions, events, interfaces | `BlueprintToolsets.BlueprintToolset`, `BlueprintToolsets.BlueprintDslToolset` | gameplay-authoring |
| Animation state machines and transitions | `AnimBlueprintToolset.AnimBlueprintDslToolset` | animation-retargeting (animation graphs reference) |
| StateTree | `state_tree_toolset.state_tree.StateTreeToolset` | gameplay-authoring |
| Behavior Tree + EQS | `AIModuleToolset.BehaviorTreeToolset`, `AIModuleToolset.EnvironmentQueryToolset` | gameplay-authoring |
| Material graphs / instances | `EditorToolset.MaterialToolset`, `EditorToolset.MaterialInstanceToolset` | pbr-material-import |
| Niagara stacks/systems | `NiagaraToolsets.NiagaraToolset_System` | niagara-authoring |
| Gameplay Ability + Tags | `GASToolsets.GameplayAbilityToolset`, `GameplayTagsToolset.GameplayTagsToolset` | gameplay-authoring |
| UMG / MVVM | `UMGEditor.WidgetBlueprintEditorSubsystem`, `MVVMToolset.MVVMToolset` | ui-authoring |
| MetaSounds discovery, inspection, graph batching | `MetaSoundToolset.MetaSoundDiscoveryToolset`, `MetaSoundToolset.MetaSoundInspectionToolset`, `MetaSoundToolset.MetaSoundAuthoringToolset` | audio-authoring |
| Sequencer / Control Rig | `SequencerScripting.MovieSceneSequenceExtensions`, `ControlRigEditor.ControlRigSequencerEditorLibrary` | cinematic-authoring |
| Data Tables / World Partition | `EditorToolset.DataTableToolset`, `Engine.WorldPartitionBlueprintLibrary` | gameplay-authoring / pcg-world-generation |

Focused complementary UE 5.9 catalog inspection (2026-12-24): `DataflowEditor.DataflowScriptingSubsystem`, `DataflowAgent.DataflowAgentToolset`, `ChaosClothAssetToolset.ChaosClothAssetToolset` and `PhysicsToolsets.PhysicsAssetToolset` are exposed. These do **not** establish authoring of Geometry Script, Landscape, Water Bodies, Geometry Collections or Chaos Vehicles through dedicated MCP tools; investigate project plugins, reflection and schemas at first production use.

No specific native toolset for Smart Objects, Navigation authoring, Common UI or Substrate is asserted here. Check engine/project skills, reflection, plugins and native data assets. Absence of a dedicated toolset does **not** prove missing engine support.

## Risk tiers

- **Routine** (compile/readback, no benchmark): graph DSL, Blueprint interface/dispatcher, MaterialInstance parameters, Niagara user parameters, UMG widget tree, Data Tables.
- **Small disposable fixture if needed**: StateTree/BT/EQS, AnimBlueprint transitions, layered Substrate, GAS runtime activation, replication, Control Rig compatibility.
- **Production-driven only**: Mass Entity, World Partition streaming/HLOD, Smart Objects, networked multiplayer parity. Do not make a blanket benchmark matrix.
