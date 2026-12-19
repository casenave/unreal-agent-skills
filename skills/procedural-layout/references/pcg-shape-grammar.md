# PCG Shape Grammar Framework (PCGPrimitives) and native grammar nodes

Two different things share the name "grammar" in UE 5.9 PCG; check which one the task needs.

## 1. Shape Grammar Framework (PCGPrimitives plugin)

Procedural layout along splines from data assets. Discover the shipped definitions and rules first; the engine skill is readable through MCP:

- `ToolsetRegistry.AgentSkillToolset.ListSkills` -> find `/PCGToolset/Skills/Skill_PCGShapeGrammarDefinition.Skill_PCGShapeGrammarDefinition_C`, then `GetSkills(skillPaths=[...])` returns the full instructions.
- Examples: `/PCGPrimitives/Examples/Basics/Basics_AssignRule_BuildingFacade`, `Basics_SpawnAssetsAlongASplineWithShapeGrammar`, `/PCGPrimitives/Grammar/PCG/ShapeGrammar_Module`, level `/PCGPrimitives/Levels/ShapeGrammar_Demo`; graph template `TPL_Showcase_ShapeGrammar` in the PCG plugin.
- Engine source of truth for the grammar string fields: `Engine/Plugins/PCG/Source/PCG/Public/Grammar/PCGGrammar.h`.

### Data model

`BP_ShapeGrammarDefinition` (data asset) -> `Slots` (STC_Slot[]) -> `shape Grammar Rules` (refs to `BP_ShapeGrammarRule` assets) -> `rule` (STC_Rule) -> `modules Infos` (STC_Module[], symbol -> static mesh).

Definition properties: `Slots`, `main Grammar` (slot ordering/repetition), `rule Grammar`, `use Grammar` (false = place slots literally, no grammar logic), `orientation` (`vertical` = stacked floors, `horizontal` = side-by-side lanes), `Spawn on` (`Spline`; segmentation is done upstream with `Extract_Segments`), `Center base`, `Centered Spline`, `Reverse Spline`, `Description`, `Minimum Size`.

STC_Slot: `symbol`, `size` (cm), `scalable`, `mirror`, `offset` {x,y,z} (z raises a slot: floor bands, curbs), `is corner`, `shape Grammar Rules`. A corner slot solves corners/curves from a cascading priority grammar (large angle pieces first, e.g. `C90*, C45*, C22*, ...`). Several rules on one slot render layered at the same position.

STC_Rule: `grammar`, `override profile grammar` (true = use this rule's own grammar), `position on slot` (0..1; 0.5 centred, small values near the front edge), `modules Infos`, `use up vector`/`up vector`, `rand Pos Range`, `rand Rot Range`, `rand Scale Range`, `pos Offset`, `override scale`, `spawn Spline Mesh`, spline-mesh fields.

STC_Module: `symbol`, `mesh` (or `None` for an invisible gap of a chosen `size`), `scalable` (assumes `meshForwardAxis` X), `guessSize`, `size`, `guessPivotOffset` (prefer true for environment meshes), `pivotOffset`, `meshForwardAxis` (X/Y/Z), `flipForwardAxis`, `debugColor`.

### Grammar string syntax

- `A` once, `A, B` in sequence, `A*` as many as fit, `A+` at least once then as many as fit.
- `[A, B]` group, `[A, B]*` repeat group, `[A, B]2` group exactly twice.
- `{A, B, C}` random choice, `{A:2, B:1}` weighted choice.
- `<A, B, C>` priority: first one that fits.
- `()` is invalid; use `[]` for grouping. Symbols must match the `symbol` fields exactly (slot symbols for the slot grammar, module symbols for the module grammar).

### Creation and editing

Create data assets of class `BP_ShapeGrammarRule_C` / `BP_ShapeGrammarDefinition_C` (AssetTools), write `rule` / definition properties with the COMPLETE struct and arrays (partial array writes replace the whole array), save, then read back. Same pattern shown in the engine skill with `create_data_asset` / `set_properties`.

### How it is consumed

`Assign_ShapeGrammarDefinition` is a PCG **primitive**, not a native node. `PCGToolset.ListNativeNodes` / `GetNativeNodeSchema` do not list it (`... is not in available nodes`); add it with `AddSubgraphNode` using `/PCGPrimitives/Primitives/Assign/Assign_ShapeGrammarDefinition.Assign_ShapeGrammarDefinition` and discover its parameters with `GetGraphSchema` on the node.

Input: spline, closed spline or Polygon2D. Parameters: `ShapeGrammarDefinition`, `Size` (cm, max cross-section to fill; scalable slots adapt), `UseAttributeForSize` (per-point attribute), `SpawnAssets`. Outputs: `Footprints` (2D polygon, reusable as an exclusion area) and `Points` (one point per placed module).

`Spawn on` must be `Spline`. Always set `size`, `meshForwardAxis` and pivot from the real mesh bounds (`get_bounds()`), never from nominal dimensions.

### Limits to plan around

The framework fills a spline: facades, roads, sidewalk strips, floor bands. It does not by itself produce multi-storey interiors, slabs with stair openings, stairs, railings, roofs and per-piece collision. For a full building generator use a hybrid: Shape Grammar for the facade/module sequences (and as a showroom graph if only part is driven by it), a deterministic builder for the shell, roof, floors, stairs and collision. Report which share each part is, and do not silently replace the whole grammar with Python.

## 2. Native grammar nodes (PCGGrammarSelection)

`Print Grammar` and `Select Grammar` are native PCG nodes; `PCGGrammarSelection` is the struct used where a grammar is chosen (settings field `grammar`, `grammar string`, or attribute mode). `Select Grammar` picks a grammar per point by comparing an input attribute against ordered criteria (`key`, `comparator`, `first value`, `second value`, `grammar`), with `copy key for unselected grammar` to pass the key through when nothing matches. `Print Grammar` writes the interpreted result as an Attribute Set. Use these when a grammar string must vary per point or be debugged, not for mesh placement.

## 3. Python authoring notes (UE 5.9)

Alternative to creating the assets from the class factory: duplicate `SGD_empty` / `RULE_empty` with
`EditorAssetLibrary.duplicate_asset` and write the properties on the copy.

- `STC_Rule`, `STC_Slot`, `STC_Module` are not attributes of `unreal`; obtain the struct classes from
  an existing asset: `type(sgd.Slots[0])`, `type(rule.modules_infos[0])`. Enums likewise:
  `type(sgd.orientation).VERTICAL`, `type(sgd['Spawn on']).SPLINE`, `unreal.AxisType.X`.
- Duplicate `SGD_empty` / `RULE_empty` with `EditorAssetLibrary.duplicate_asset` and set properties
  in snake_case (`shape_grammar_rules`, `modules_infos`, `override_profile_grammar`, ...). Set the
  whole arrays and save both assets.
- Graph wiring: add `Subgraph(Create_Spline_line)` with `{"length": L, "position": {...}, "rotation": {...},
  "atWorldOrigin": true}`, `AddSubgraphNode` the Assign primitive, `ConnectNodePins` Out -> PrimaryInput,
  then run `PCGToolset.ExecuteGraphInstance` on the volume's PCG component.

## 4. Observed runtime behaviour (validate in your version)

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
