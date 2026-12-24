# Upstream source register

Research snapshot: 2026-12-20. Revisions were retrieved from repository branch heads; individual paths inspected during the research, not a full upstream audit. This migration adds original project-specific guidance, not vendored files, code, images or external runtime dependencies. No upstream text is required for normal deployment. For future actual reuse, check the exact file license and preserve required notices; if no permission is declared, do not copy. External tests and claims are not local evidence.

| Repository / pinned revision | License observed | Selected reference and disposition |
|---|---|---|
| [EpicGames/unreal-engine-skills-for-claude-code-plugin](https://github.com/EpicGames/unreal-engine-skills-for-claude-code-plugin/tree/0e27bde2b55c5d3f6948532f4296aaa3654d8f4b) | MIT | skills/unreal-mcp, unreal-skill, create-toolset; discovery, scope, recovery and authoring conventions. Claude-specific hooks/config excluded; do not adopt indiscriminate save/stop advice. |
| [chongdashu/unreal-5.9-skill](https://github.com/chongdashu/unreal-5.9-skill/tree/a19e1c71594f2d084d0c20cc92904c7d9f8890d0) | MIT for skill; separate CC BY-NC images per CONTENT-LICENSE.md | unreal-5-9 and references/editor-python, drivable-game, sharing-an-editor, capture-and-recording, packaging, web; field lessons, instrumentation and release testing. Mainly macOS/preview observations, no imported images/scripts. |
| [kevinpbuckley/unreal-engine-skills](https://github.com/kevinpbuckley/unreal-engine-skills/tree/acb94992f1a16f0888628fb54791d84663805ea9) | No declared license at inspected revision | core skill index, AI toolsets, editor Python, PIE, profiling, evals/README.md. Consult as a reference only; no copied content. Author reports rechecking 5.9.0 API names; not all workflows rerun. |
| [gamedev-skills/awesome-gamedev-agent-skills](https://github.com/gamedev-skills/awesome-gamedev-agent-skills/tree/47ad654288b1dfa9056d8109af64e0e337e9e4d9) | Apache-2.0 | workflows/game-loop and discipline index for game feel, level design, visuals, UI, audio and performance; independent production-loop guidance. |
| [quodsoler/unreal-engine-skills](https://github.com/quodsoler/unreal-engine-skills/tree/f3742d7b688690810df369802b90430324e380b9) | MIT | UE 5.8 C++ skills including Niagara and gameplay architecture; use as technical reading, recheck UE 5.9 headers/runtime. No code copied. |
| [scenario-labs/skills](https://github.com/scenario-labs/skills/tree/ba5474f9524b504f77834029e88bc6eac863325d) | MIT | game-engines/unreal pipeline automation, performance and discipline catalog; some 5.8 scripts only offline-tested. No Scenario service, script or dependency added. |
| [LichAmnesia/unreal-engine-agent-skills](https://github.com/LichAmnesia/unreal-engine-agent-skills/tree/e62e8b5982406e52d311d49f77087e526bbb4807) | MIT | Catalog of state ownership, collision contracts, deterministic tests and feature maturity; supplementary conceptual reference only. |

## Primary technical authorities
- [Unreal MCP](https://dev.epicgames.com/documentation/unreal-engine/unreal-mcp-in-unreal-editor) and [Python with AI agents](https://dev.epicgames.com/documentation/unreal-engine/using-python-with-ai-agents-in-unreal-engine?application_version=5.9).
- [PCG and LLMs](https://dev.epicgames.com/documentation/unreal-engine/working-with-pcg-and-llms-using-unreal-mcp-in-unreal-engine?application_version=5.9).
- Current target engine's tool registry, native skills, reflection and headers/stubs; verify with actual execution as authorized.
- Existing local skill evidence and validated workflow, not third-party claims.

## Follow-up research — 2026-12-21 (source-supported, not target-tested)

No outside source code or assets were copied; the following are references for independently written procedures. Source claims are not local UE 5.9 measurements.

| Source | Finding applied in existing skills |
|---|---|
| [Epic Semantic Search](https://dev.epicgames.com/documentation/unreal-engine/semantic-search-in-unreal-enigne) and [PCG/LLM guide](https://dev.epicgames.com/documentation/unreal-engine/working-with-pcg-and-llms-using-unreal-mcp-in-unreal-engine?application_version=5.9) | Experimental semantic index, separate compatible caption and embedding endpoints, native search toolset; explicit selection/context over blind discovery. Configuration/endpoint access not tested. |
| [tc-imba/ue-official-mcp](https://github.com/tc-imba/ue-official-mcp/tree/a4a73a1ec33c2230feeb8ae160032730bb52341d) | README documents a generated engine-patch-specific catalog. Use compact signatures for routing, full live schema for calls; no stale 5.8 contracts imported. |
| [edemaistre/unreal-expert-skills](https://github.com/edemaistre/unreal-expert-skills/tree/4ef81d118962342463f2f21ae015610737fcc49b) | `unreal-expert/SKILL.md` reports a 5.8.3 material-kit batching comparison (13 vs 66 agent turns); independent pattern of reusable image/contact sheet, audit and profiling helpers. No license assumption or code reuse. |
| [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent/tree/56f3291eb257495cae86a770eef03d6c7c21b5f8/optional-skills/creative/unreal-mcp) | Advanced workflows documents 36 components in one UE 5.8 programmatic call. Confirms existing batching policy; old tool signatures not imported. |
| [Believer Claireon](https://github.com/believer-oss/Claireon/tree/89bee2f4c62d1df625cca71ae66e7c81a415a009) / [studio write-up](https://believer.gg/introducing-claireon-our-open-source-unreal-plugin-for-agentic-workflows/) | Small discovery/execution surface, compact outputs and extensible tools, production self-report. Do not install its plugin, proxy or change network access. |
| [unreal-mcp-proxy](https://github.com/rapina/unreal-mcp-proxy) | Public README found via web research described local call histories, similar failures and diagnosis annotations; repository connector could not retrieve a pinned revision (404). Concept only, not a dependency or inspected implementation. |
| [Holodeck (CVPR 2024)](https://arxiv.org/abs/2312.09067) | Specify spatial relations, solve constraints deterministically using existing meshes. Adapt design concept only; no claim of equivalent outdoor UE results. |
| [Epic ISM documentation](https://dev.epicgames.com/documentation/unreal-engine/instanced-static-mesh-component-in-unreal-engine) | Group genuinely repeated static meshes where shared component properties/selection behavior are acceptable; actual performance must be measured. |

The frame-time summarizer is new independent standard-library code. It processes an exported CSV with explicit column and units, not an Unreal API, and does not change editor state. Runtime compatibility of new skill procedures remains unverified; preserve existing permission, asset-first, batching and actual-pixel safeguards.

## Focused follow-up audit — 2026-12-24

All four upstream repositories' `LICENSE` files were retrieved via the connected GitHub API and declare MIT; where material is copied, retain copyright and license notices. **No upstream code or prose was copied** in this PR; local playbooks are newly authored and linked. Earlier pinned revisions in this register remain historical snapshots; this pass inspected current default-branch content and does not claim matching the old pinned SHAs.

| Source | Inspected material | Adopted selectively | Not imported |
| --- | --- | --- | --- |
| [EpicGames/unreal-engine-skills-for-claude-code-plugin](https://github.com/EpicGames/unreal-engine-skills-for-claude-code-plugin) | README, published skill topology and LICENSE (MIT, Epic Games 2026) | Engine-provided skills/toolset discovery, official ownership and scope | Claude plugin hooks/config; another MCP |
| [quodsoler/unreal-engine-skills](https://github.com/quodsoler/unreal-engine-skills) | skill index, Blueprint interop / StateTree domain skills, LICENSE (MIT, quodsoler 2025) | Domain-level reusable architecture and decision points | UE 5.8 C++ snippets treated as UE 5.9 MCP calls |
| [Tractatuz/ue-agent-toolkit](https://github.com/Tractatuz/ue-agent-toolkit) | ue-implement skill and toolkit tree, LICENSE (MIT, Kyungnam Kim 2026) | Scoped asset-edit sequence, correct authoring surface, readback | Embedded UnrealMCPToolsets plugin/server and parallel editor writers |
| [CarlxsMG/UEAgent](https://github.com/CarlxsMG/UEAgent) | ueagent-blueprint-actor skill, test/registry tree, LICENSE (MIT, CarlxsMG 2026) | Whole-Blueprint creation, graph composition and compile/readback pattern | UEAgent-specific tools, toolsets or saved asset semantics |

Epic technical references: [sample and tutorial index](https://dev.epicgames.com/documentation/en-us/unreal-engine/samples-and-tutorials-for-unreal-engine), [Unreal MCP](https://dev.epicgames.com/documentation/unreal-engine/unreal-mcp-in-unreal-editor), and [using Python with AI agents](https://dev.epicgames.com/documentation/unreal-engine/using-python-with-ai-agents-in-unreal-engine?application_version=5.9). Refer to official engine templates when available, rather than copying third-party assets. Template suitability and individual asset licensing require project-level checks.

The connected UE 5.9 MCP `list_toolsets` and focused `describe_toolsets` inspection independently confirmed presence of Blueprint graph/DSL, AnimBlueprint DSL, StateTree, BehaviorTree/EQS, Material/MaterialInstance, Niagara System, GameplayAbility/Tags, MVVM and UMG toolsets. This is **catalog evidence only**, not successful runtime authoring or API compatibility for every operation. Domain-specific readbacks, compilation and runtime behavior are explicitly deferred to actual asset work.

## Completion of complementary native-system coverage — 2026-12-24

Original on-demand reference files cover MetaSounds, Sequencer, Mass and World Partition/Data Layers/HLOD. These were authored independently from public Epic technical documentation and a **read-only** inspection of the connected UE 5.9 MCP catalog. No upstream text, code, assets or new plugin was copied/installed. Retain source/license notices if any material is later imported.

- [Epic MetaSounds](https://dev.epicgames.com/documentation/unreal-engine/metasounds-the-next-generation-sound-sources-in-unreal-engine): reusable Sources/Patches/presets, DSP, gameplay parameters; native MetaSoundDiscovery/Inspection/Authoring toolsets present (graph behavior not executed).
- [Epic Sequencer](https://dev.epicgames.com/documentation/unreal-engine/cinematics-and-movie-making-in-unreal-engine): reusable sequences, bindings, events, cameras, Control Rig; Sequencer/TemplateSequence/Director toolsets present (no playback test).
- [Epic Mass Entity](https://dev.epicgames.com/documentation/unreal-engine/overview-of-mass-entity-in-unreal-engine) and [Mass Gameplay](https://dev.epicgames.com/documentation/unreal-engine/overview-of-mass-gameplay-in-unreal-engine): fragments, traits, processors, observers, configurations, representation/StateTree; no dedicated Mass authoring toolset identified in this catalog inspection.
- [Epic PCG + World Partition](https://dev.epicgames.com/documentation/unreal-engine/using-pcg-with-world-partition-in-unreal-engine), [Data Layers](https://dev.epicgames.com/documentation/unreal-engine/world-partition-data-layers-in-unreal-engine) and [HLOD](https://dev.epicgames.com/documentation/unreal-engine/world-partition-hierarchical-level-of-detail-in-unreal-engine): composition and streaming guidance; WorldPartitionBlueprintLibrary present for editor-world pinning/actor state, but no dedicated Data Layer/HLOD authoring toolset established. WASM runtime compatibility remains unverified.

Classification: official UE 5.9 documentation = documented capabilities; connected catalog = tool availability only; live editor behavior, runtime audio, playback, Mass throughput and streamed target/WASM support = **not validated** and deferred until actual game production.
