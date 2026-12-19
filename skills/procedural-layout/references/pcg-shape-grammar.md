# PCG Shape Grammar Framework (PCGPrimitives)

Scope: Unreal Engine 5.9 with the `PCGPrimitives` plugin enabled (experimental). The framework is
a grammar-driven layout system that applies a `ShapeGrammarDefinition` (SGD) asset along spline
inputs; it is separate from the native `Print Grammar` / `Select Grammar` PCG nodes, which only
interpret grammar strings as attribute data.

## Asset model

- Definition asset: class `/PCGPrimitives/Grammar/BP/BP_ShapeGrammarDefinition.BP_ShapeGrammarDefinition_C`.
  Empty template: `/PCGPrimitives/Grammar/DataAsset/SGD_empty`.
- Rule asset: class `/PCGPrimitives/Grammar/BP/BP_ShapeGrammarRule.BP_ShapeGrammarRule_C`.
  Empty template: `/PCGPrimitives/Grammar/DataAsset/RULE_empty`.
- PCG primitive: `/PCGPrimitives/Primitives/Assign/Assign_ShapeGrammarDefinition`
  (added to a graph with `PCGToolset.AddSubgraphNode`, not `AddNode`).
- Parameters of the primitive (discover with `PCGToolset.GetGraphSchema` on the subgraph):
  `shapeGrammarDefinition`, `size` (cm, cross-section size), `useAttributeForSize`, `spawnAssets`.
- Flow: `Subgraph(Create_Spline_line)` / any spline source -> `Assign_ShapeGrammarDefinition` -> points/footprints.
  Example graphs in `/PCGPrimitives/Examples/Basics/` and the engine skill asset
  `/PCGToolset/Skills/Skill_PCGShapeGrammarDefinition` (read it with `AgentSkillToolset.GetSkills`).

## Definition structure

- `Slots` (array of `STC_Slot`): `symbol`, `size`, `scalable`, `mirror`, `offset`, `is_corner`,
  `shape_grammar_rules` (array of rule assets). One slot is a cross-section band: with
  `orientation = VERTICAL` a slot is a horizontal band stacked along Z (floor band), with
  `HORIZONTAL` it is a lane across the spline normal.
- `main Grammar`: slot symbols (e.g. `"L1, L2*, L3"`), `rule Grammar`: optional shared module grammar.
- `use Grammar`, `orientation` (`GrammarOrientation.VERTICAL/HORIZONTAL`), `Spawn on`
  (`GrammarSpawnMode.SPLINE`, always), `Center base`, `Centered Spline`, `Reverse Spline`,
  `Minimum Size`.
- Each rule (`STC_Rule`): `grammar`, `override_profile_grammar`, `position_on_slot`, `modules_infos`
  (`STC_Module`: `symbol`, `mesh`, `size`, `scalable`, `guess_size`, `guess_pivot_offset`,
  `pivot_offset`, `mesh_forward_axis`, `flip_forward_axis`).
- Grammar syntax (documented on `PCGGrammarSelection`): symbols are multi-character, modules are
  `[...]` groups, `*` fills available length, `{A:2, B:1}` weighted choice, `<A,B>` priority,
  `A,n` sequences; parentheses are not supported.

## Python authoring notes (UE 5.9)

- `STC_Rule`, `STC_Slot`, `STC_Module` are not attributes of `unreal`; obtain the struct classes from
  an existing asset: `type(sgd.Slots[0])`, `type(rule.modules_infos[0])`. Enums likewise:
  `type(sgd.orientation).VERTICAL`, `type(sgd['Spawn on']).SPLINE`, `unreal.AxisType.X`.
- Duplicate `SGD_empty` / `RULE_empty` with `EditorAssetLibrary.duplicate_asset` and set properties
  in snake_case (`shape_grammar_rules`, `modules_infos`, `override_profile_grammar`, ...). Set the
  whole arrays and save both assets.
- Graph wiring: add `Subgraph(Create_Spline_line)` with `{"length": L, "position": {...}, "rotation": {...},
  "atWorldOrigin": true}`, `AddSubgraphNode` the Assign primitive, `ConnectNodePins` Out -> PrimaryInput,
  then run `PCGToolset.ExecuteGraphInstance` on the volume's PCG component.

## Observed runtime behaviour (validate in your version)

- `spawnAssets=true` creates one `InstancedStaticMeshComponent` per grammar module mesh on the PCG
  volume actor (not separate level actors). Count instances with `get_instance_count()`; their
  transforms are world-space and inherit the volume transform.
- `size` is the cross-section extent: a scalable slot is scaled to fill it (e.g. a 300 cm module
  with `size=1800` came out 6x on Z and offset by half the size along the spline normal). For a
  fixed-height module band pass its own height and compensate the half-size offset in the line
  position.
- Grammar filling stretches only modules marked `scalable`; corners/doors stay fixed, so a facade
  of length L is filled exactly when at least one bay module is scalable.
- The executed components persist with the level after save/reload. Re-run the graph instance
  after changing the SGD or the node parameters.
