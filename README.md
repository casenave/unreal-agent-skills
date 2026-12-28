# Unreal Agent Skills

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Validate skills](https://github.com/casenave/unreal-agent-skills/actions/workflows/validate.yml/badge.svg)](https://github.com/casenave/unreal-agent-skills/actions/workflows/validate.yml)

**Model- and agent-agnostic skills for autonomous Unreal Engine development via MCP.**

A shared library of **25 skills** for building playable games, sourcing and importing assets, authoring environments, testing gameplay and iterating on real visual evidence. Designed to complement Unreal Engine 5.9's native MCP capabilities, not replace them.

Use the same skills with local or cloud models and any agent that can load skill instructions and access the required tools. No specific model provider or agent framework is required. See [compatibility](docs/compatibility.md) for tested configurations and limitations.

> [!WARNING]
> **Sign in to Fab and Quixel Bridge first when using these catalogs** so the agent can search their assets.
>
> **Asset-first, not modeling-first.** Before creating complex assets, search the Unreal project, local cache and relevant external catalogs for suitable, legally usable resources. Reuse, adapt and assemble existing assets first, then verify the actual in-engine result.
>
> If no suitable asset exists, explain the alternatives and obtain user approval before undertaking complex custom 3D modeling. Primitives and procedural geometry are appropriate for blockouts and genuinely parametric structures, not as substitutes for high-quality assets.

## Why use skills alongside Unreal MCP?

Unreal MCP gives agents the tools to act in the editor. Skills provide reusable production workflows that guide what to do, in what order, and how to verify the result.

| Unreal MCP provides | Unreal Agent Skills adds |
| --- | --- |
| Editor operations and tool schemas | Workflow selection, capability discovery and efficient sequencing of operations |
| Asset and actor manipulation | Asset-first sourcing, license checks, import and integration practices |
| Level and gameplay authoring capabilities | Production workflows connecting design, implementation and playtesting |
| Screenshots and runtime inspection | Visual critique, iterative refinement and acceptance criteria |
| Testing and profiling capabilities | Verification strategies, performance checks and evidence-based completion |

The goal is greater autonomy, better production quality and lower context and tool-call overhead. These benefits are to be measured against native MCP alone using the [evaluation suite](evals/README.md).

## Quick start

### Agent skills CLI (Node.js)

For clients supported by the npm-distributed [skills CLI](https://github.com/vercel-labs/skills):

```sh
npx skills add casenave/unreal-agent-skills --list
npx skills add casenave/unreal-agent-skills
```

Select the skills and target agents in the installer. To install a single skill:

```sh
npx skills add casenave/unreal-agent-skills --skill unreal-mcp-workflow
```

This installs instructions, not Unreal Engine, MCP servers or asset-library utilities. CLI installation has not yet been tested by this project. Verify that your client can also read the installed references.

### Direct installation (any platform)

Clone or download this repository and expose the entire `skills/` directory to your client's documented skill loader, preserving references and scripts. No Windows adapter is required. For arbitrary named Windows destinations, see [generic deployment configuration](integrations/windows/README.md#generic-destinations-windows).

### Optional Git and Windows shared deployment

```powershell
git clone https://github.com/casenave/unreal-agent-skills.git
cd unreal-agent-skills
.\scripts\Install.ps1 -Targets Unreal
.\scripts\Install.ps1 -Targets Unreal -Apply
.\scripts\Test.ps1 -Targets Unreal
```

The first installer command previews changes. For OpenCode, Pi, Hermes, remote MCP clients and optional automatic synchronization, follow [SETUP.md](SETUP.md) and [harness bootstrap](docs/harness-bootstrap.md). Do not combine independent CLI installations with the managed shared directory without reviewing existing paths.

## Example prompts

- "Build a playable medieval dungeon with a locked door, a hidden key and a clear exit. Reuse suitable licensed assets and playtest the full route."
- "Improve the lighting and visual composition of this level. Inspect before-and-after captures and preserve gameplay."
- "Profile this level, identify the main bottleneck, and verify improvements under identical conditions."

These illustrate intended workflows, not completed demonstrations. See the [evaluation suite](evals/README.md) for reproducible tasks and acceptance criteria.

## Skill catalog

| Area | Skills |
| --- | --- |
| Agent workflow | [unreal-mcp-workflow](skills/unreal-mcp-workflow/SKILL.md), [skill-maintenance](skills/skill-maintenance/SKILL.md) |
| Game production | [game-production](skills/game-production/SKILL.md), [gameplay-authoring](skills/gameplay-authoring/SKILL.md), [gameplay-testing](skills/gameplay-testing/SKILL.md) |
| World and art | [procedural-layout](skills/procedural-layout/SKILL.md), [art-iteration](skills/art-iteration/SKILL.md), [visual-review](skills/visual-review/SKILL.md) |
| PCG production | [pcg-world-generation](skills/pcg-world-generation/SKILL.md), [pcg-graph-composition](skills/pcg-graph-composition/SKILL.md), [pcg-playability](skills/pcg-playability/SKILL.md), [pcg-art-direction](skills/pcg-art-direction/SKILL.md), [pcg-validation-optimization](skills/pcg-validation-optimization/SKILL.md) |
| Asset pipeline | [asset-discovery](skills/asset-discovery/SKILL.md), [asset-licensing](skills/asset-licensing/SKILL.md), [asset-import](skills/asset-import/SKILL.md), [pbr-material-import](skills/pbr-material-import/SKILL.md), [animation-retargeting](skills/animation-retargeting/SKILL.md) |
| Presentation | [niagara-authoring](skills/niagara-authoring/SKILL.md), [effekseer-import](skills/effekseer-import/SKILL.md), [audio-authoring](skills/audio-authoring/SKILL.md), [ui-authoring](skills/ui-authoring/SKILL.md), [cinematic-authoring](skills/cinematic-authoring/SKILL.md) |
| Delivery | [performance-profiling](skills/performance-profiling/SKILL.md), [packaging-deployment](skills/packaging-deployment/SKILL.md) |

## Design principles

- **Native-first:** complement Unreal's tools and skills; discover live capabilities instead of assuming APIs.
- **Asset-first:** reuse suitable licensed assets before custom modeling.
- **Context-efficient:** load compact, composable skills on demand; keep detailed recipes in references and batch operations where appropriate.
- **Production-oriented:** prioritize playable, coherent results and iterative visual and runtime verification.
- **Safe autonomy:** preserve existing work, favor reversible changes and respect authorization boundaries.
- **Evidence-driven:** turn reproducible lessons into portable improvements through reviewed pull requests.

For live editor work, start with [unreal-mcp-workflow](skills/unreal-mcp-workflow/SKILL.md); for complete games, use [game-production](skills/game-production/SKILL.md).

## Reusable script toolbox

Skills include small, reviewed Python helpers alongside optional references, published by the existing skill sync. Reuse these instead of rewriting per-task validation loops. No new plugin or dependencies are required.

- [Procedural validation toolkit](skills/pcg-validation-optimization/references/validation-toolkit.md): [script](skills/pcg-validation-optimization/scripts/validation_toolkit.py) - mesh/physics collision, terrain seams, instance support/AABBs, serial seed audits with restoration, owned PIE traversal, targeted saves. Explicit inputs and callbacks, no unsolicited editor changes.
- [MICRO cooperative execution wrapper](skills/unreal-mcp-workflow/scripts/micro_execution.py): offline-tested host-side monotonic watchdog, telemetry and one-batch baseline/readback/verified-save-or-verified-rollback flow with exact-package guarded dispatch; local wrapper boundary only, not an OpenCode hook or hard editor interrupt.
- [Frame-time analysis](skills/performance-profiling/references/compact-analysis.md): deterministic summary of authorized CSV profiling data.
- [C09 adaptive orchestration helpers](tools/c09_orchestration/README.md): portable scope locks, shared writer-cap wrapper, DAG/manifest barrier runner and offline tests for multi-session Unreal work; see [C09 report and limitations](docs/c09-adaptive-orchestration.md).

Run the offline unit suite from repository root: `python -B -m unittest discover -s evals -p "test_*.py"`. Offline tests do not establish live Unreal compatibility. Current collision, seam and instance-support smoke tests and remaining runtime gaps are documented with the toolbox.

## Validation and compatibility

Structural CI checks skill metadata, reference links, context budgets, evaluation definitions and PowerShell syntax. The [behavioral evaluation scenarios](evals/README.md) define reproducible acceptance tests; they are not a claim that all workflows have passed in Unreal.

See [compatibility](docs/compatibility.md), [upstream sources](docs/upstream-sources.md) and [contribution guidance](skills/skill-maintenance/SKILL.md). Some workflows require separately installed host-side asset-library utilities; inspect prerequisites before executing.

## License

This project is licensed under the [MIT License](LICENSE). External assets and referenced third-party projects retain their respective licenses.
