# Native system coverage and upstream reuse

Use this reference when selecting a native Unreal system for a new gameplay or production requirement. Keep common MCP execution and validation rules in the existing workflow skill; do not copy them into each domain skill.

## Priorities

- First: Blueprint reusable components, interfaces, events and data-driven configuration; AI via StateTree, navigation, Behavior Trees, EQS and Smart Objects; animation graphs; materials and Niagara.
- Next, when needed: GAS and Gameplay Tags, Enhanced Input, UMG/Common UI/MVVM, Data Assets and Data Tables, SaveGame, replication, MetaSounds and Sequencer.
- Scale-dependent: Mass Entity, World Partition, Data Layers and HLOD.

Prefer existing functional assets and native templates to rebuilding systems. Inspect dependencies, licensing and engine compatibility before importing. Verify the live MCP tool registry before choosing an authoring path. Do not treat documentation examples as verified live tool contracts.

## Upstream candidates (reviewed in the source register)

- https://github.com/epicgames/unreal-engine-skills-for-claude-code-plugin
- https://github.com/quodsoler/unreal-engine-skills
- https://github.com/Tractatuz/ue-agent-toolkit
- https://github.com/CarlxsMG/UEAgent
- https://dev.epicgames.com/documentation/en-us/unreal-engine/samples-and-tutorials-for-unreal-engine

Before importing any material, verify its source revision and license, retain required notices, compare against existing skills, and prefer a reference link over duplicated instructions. Do not install competing MCP servers merely to reuse guidance. No upstream content has been copied; original domain references are linked below.

## Official examples and before-reimplementation gate

For complex native mechanisms or unfamiliar systems, **MUST** consult task-matched rows in the [official example crosswalk](official-example-crosswalk.md) *before implementing custom Python/C++ substitutes*. Inspect matching project/engine example assets first and document concrete limitations. This is a conditional reference, not a blanket read. Documentation is not an executable MCP contract.

## Acceptance

Inventory existing skills and map each missing capability to one canonical owner. Extend existing skills before creating overlapping ones. Keep SKILL.md within repository context limits. Validate links and repository CI. Defer live validation of unverified capabilities to their first authorized production use; do not run new benchmarks for this PR.

## Repository inventory (PR 36 baseline)

Scope: all 25 SKILL.md files and the reference filename index at commit `0e1ffc9850178f17444f7b68b17538b49ec81ca2`. This is a documentation inventory, not a claim that every reference or engine capability was exercised. The source register is [docs/upstream-sources.md](../../../docs/upstream-sources.md); use it rather than maintaining another attribution register.

| Existing canonical skill | Documented responsibility | Extension or boundary |
| --- | --- | --- |
| unreal-mcp-workflow | Discovery, ownership, batching, recovery | Shared execution rules only |
| skill-maintenance | Portable changes, provenance, contribution and validation | Upstream review and evidence |
| game-production | Vertical slice, milestone routing, acceptance | Select native systems; no domain recipes |
| gameplay-authoring | Blueprint DSL, C++, input, collision, navigation, state | Blueprint composition, AI, GAS, data-driven state, persistence, replication |
| gameplay-testing | PIE input, state and regression evidence | Behavior checks for all gameplay systems |
| procedural-layout | Spatial constraints, modular kits, grammar, layout regeneration | Geometry Script and layout contracts |
| art-iteration | Visual design and correction passes | Route technical changes to domain owner |
| visual-review | Actual pixels, comparable captures, image transport | Shared visual evidence |
| pcg-world-generation | Native world layers, biomes, tiled expansion | World-scale generation and streaming integration |
| pcg-graph-composition | Graph data, exclusions, parameters, ownership | Subgraphs and orchestration (PR 35) |
| pcg-playability | Generated collision, spawn, nav, traversal | Generated geometry only |
| pcg-art-direction | Semantic dressing, asset fit, theme | Appearance of generated environments |
| pcg-validation-optimization | Determinism, generation metrics, toolbox | PCG-specific checks, reuse common probes |
| asset-discovery | Asset-first search and selection | Existing templates and examples |
| asset-licensing | Asset rights and external skill/script provenance | Canonical attribution rules |
| asset-import | Manifest, import/reimport and receipts | Shared ingestion |
| pbr-material-import | PBR graphs, parameters, instances, texture/FBX repair | General material functions, layers, Substrate |
| animation-retargeting | Native IK retargeting, runtime animation verification | Keep retargeting distinct from animation graph authoring |
| niagara-authoring | Emitter/system parameters, compile, runtime and scalability | Reusable modules, emitters and system templates |
| effekseer-import | Licensed Effekseer integration | Existing effects only; native Niagara preferred for new work |
| audio-authoring | MetaSounds, events, attenuation, concurrency and playback | Reusable procedural graphs and mixing |
| ui-authoring | UMG, layouts, bindings, focus and transitions | Common UI and MVVM |
| cinematic-authoring | Sequencer, binding, tracks, Control Rig and playback | Reusable sequences; coordinate with animation |
| performance-profiling | Frame time, memory, CPU/GPU, scalability | Runtime performance for all systems |
| packaging-deployment | Cook/build/stage, standalone and web parity | Target-specific compatibility |

### Baseline gaps recorded before implementation (historical)

- Highest leverage: Blueprint reusable components/interfaces/dispatchers/functions and safe graph edits; AI authoring beyond path checks (StateTree, Behavior Trees, EQS, Smart Objects); animation graph/state machines, blend spaces, montages and Control Rig; material functions and instances beyond PBR import. Investigate native skills before adding local recipes.
- Extend existing gameplay-authoring references for GAS/tags, Enhanced Input and Character Movement, Data Assets/Tables, SaveGame, authority/replication and general physics. For AI and animation graph authoring, assess whether distinct on-demand skills are warranted only after upstream comparison; avoid making retargeting or general gameplay skills monolithic.
- Extend Niagara, UI and audio owners in place; Sequencer already has an owner. World Partition, Data Layers, HLOD and Mass Entity are scale-dependent; their canonical owners and on-demand recipes are now recorded below.
- Keep generation logic in PCG, gameplay logic in native gameplay systems, and cross-domain verification in the existing testing/visual/performance owners. Preserve all PCG recipes and coordinate with PR 35 rather than duplicating them here.

No external content was copied or live benchmark run during this inventory. The subsequent matrices and source register record the completed documentation audit; target behavior remains production-validation only.

## Reviewed upstream ↔ canonical owner matrix (2026-12-24)

These are *selective, independently written adaptations*, not copied skill text or imported MCP servers. Full source and license register: [upstream sources](../../../docs/upstream-sources.md).

| External input | Useful principle | Local integration | Explicitly excluded |
| --- | --- | --- | --- |
| EpicGames official three skills | Native registry/skill discovery; scoped toolset workflows | common authoring playbook, asset-first routing | Claude-specific hooks, competing installation |
| Quod Soler UE 5.8 C++ skills | Blueprint interface/delegate architecture, StateTree, movement, animation, GAS, rendering and Mass domain distinctions | gameplay, animation, material, FX and UI references | 5.8 source signatures used as MCP contracts |
| Tractatuz toolkit | separate analysis vs implementation; scoped asset readback/compile/commit | common execution/readback recipe | its MCP server, agents and plugin payload |
| UEAgent | compose a complete Blueprint from components + graph then lint/readback | Blueprint composition and compile/readback recipe | UEAgent-specific command names, server or automatic spawn |

| System | Canonical owner | Reference | Native UE 5.9 catalog evidence |
| --- | --- | --- | --- |
| Blueprint reuse, graph composition | gameplay-authoring | native-gameplay-systems | BlueprintToolset + BlueprintDslToolset |
| StateTree, BT, EQS, Nav, Smart Objects | gameplay-authoring | native-gameplay-systems | StateTree, BehaviorTree, EnvironmentQuery (not all nav/Smart Objects) |
| AnimBlueprint, locomotion, Control Rig | animation-retargeting / cinematic-authoring | native-animation-graphs | AnimBlueprintDslToolset, ControlRigSequencer |
| Materials, instances, Substrate | pbr-material-import | native-material-graphs | MaterialToolset + MaterialInstanceToolset; Substrate unconfirmed |
| Niagara | niagara-authoring | native-niagara-systems | NiagaraToolset_System |
| GAS/tags, input, data, persistence, network, physics | gameplay-authoring | native-gameplay-systems | GameplayAbility, GameplayTags, DataTable; remainder contextual |
| UMG, Common UI, MVVM | ui-authoring | native-ui-systems | WidgetBlueprintEditorSubsystem + MVVM; Common UI unconfirmed |
| Sequencer | cinematic-authoring | native-sequencer | SequencerScripting, TemplateSequenceEditor, SequencerDirectorToolset, ControlRigSequencer |
| MetaSounds | audio-authoring | native-metasounds | MetaSoundDiscovery/Inspection/Authoring toolsets |
| Mass Entity | gameplay-authoring | native-mass-entity | engine docs; no dedicated Mass toolset identified |
| World Partition, Data Layers, HLOD | pcg-world-generation | native-world-partition | WorldPartitionBlueprintLibrary (editor pinning); other authoring toolsets unconfirmed |

**Status:** source/license and live *catalog* inspected; no new live asset mutation or benchmark was run. Blueprints/AI/animation/material/FX/UI receive actionable routing now. Actual system support must be confirmed from per-tool schemas, then production validation. All four remaining complementary domains have on-demand original recipes and a canonical owner; documentation is complete, runtime testing is deliberately deferred. Underlying source register is the sole attribution authority.
