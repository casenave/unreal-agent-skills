# Native system coverage and upstream reuse

Use this reference when selecting a native Unreal system for a new gameplay or production requirement. Keep common MCP execution and validation rules in the existing workflow skill; do not copy them into each domain skill.

## Priorities

- First: Blueprint reusable components, interfaces, events and data-driven configuration; AI via StateTree, navigation, Behavior Trees, EQS and Smart Objects; animation graphs; materials and Niagara.
- Next, when needed: GAS and Gameplay Tags, Enhanced Input, UMG/Common UI/MVVM, Data Assets and Data Tables, SaveGame, replication, MetaSounds and Sequencer.
- Scale-dependent: Mass Entity, World Partition, Data Layers and HLOD.

Prefer existing functional assets and native templates to rebuilding systems. Inspect dependencies, licensing and engine compatibility before importing. Verify the live MCP tool registry before choosing an authoring path. Do not treat documentation examples as verified live tool contracts.

## Upstream candidates (pending individual review)

- https://github.com/epicgames/unreal-engine-skills-for-claude-code-plugin
- https://github.com/quodsoler/unreal-engine-skills
- https://github.com/Tractatuz/ue-agent-toolkit
- https://github.com/CarlxsMG/UEAgent
- https://dev.epicgames.com/documentation/en-us/unreal-engine/samples-and-tutorials-for-unreal-engine

Before importing any material, verify its source revision and license, retain required notices, compare against existing skills, and prefer a reference link over duplicated instructions. Do not install competing MCP servers merely to reuse guidance. No upstream content has been imported by this initial reference.

## Acceptance

Inventory existing skills and map each missing capability to one canonical owner. Extend existing skills before creating overlapping ones. Keep SKILL.md within repository context limits. Validate links and repository CI. Reserve live benchmarks for uncertain, high-leverage capabilities; use small fixtures and targeted checks rather than exhaustive demonstrations.
