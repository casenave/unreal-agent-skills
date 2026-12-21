# Compatibility and evidence

Target: currently installed UE 5.9 native MCP. PC1 local harnesses read the physically published shared library via their configured discovery paths; PC2 exposes shared capabilities to remote clients through AgentPluginToolset. Both deployments derive from main. Do not copy upstream plugins, add MCP servers, or expose ports. Native skills are separate from our repository and may differ by project/plugin/engine version.

On 2026-12-20 a read-only MCP survey returned 85 native skill entries (including overlapping PCG registrations) and 11 shared skills, no discovery warnings, and Editor plus existing PIE worlds. No edits or gameplay test were performed. Available toolsets included Python, Blueprint DSL, UI, MetaSound, Niagara, navmesh, capture, automation and performance. A listed toolset is not proof every tool can run. Re-discover live schema and matching skill at use time. Never use historical project names or paths as defaults.

| Task | Shared workflow | Native skills/toolsets to discover |
|---|---|---|
| Live edit | unreal-mcp-workflow | PythonScriptingTools, native discovery and domain toolsets |
| Blueprint gameplay | gameplay-authoring, gameplay-testing | BlueprintBasics, DSL, Input, navigation |
| PCG | procedural-layout | graph generation, inspection, shape grammar, runtime validation, performance |
| VFX/audio | niagara-authoring, audio-authoring | Niagara fundamentals/renderers/optimization; MetaSound fundamentals/recipes/presets/performance |
| UI/cinematics | ui-authoring, cinematic-authoring | UMG/MVVM/navigation/widget animation; Sequencer bindings, camera, Control Rig, movie render |
| Build and perf | packaging-deployment, performance-profiling | build diagnosis, log triage, headless run, trim/measure, actual profiler tools |
| Visual feedback | visual-review, art-iteration | SceneCaptureDiagnostics, real image delivery |
| Semantic assets (optional, source-supported) | asset-discovery | Semantic Search and Semantic Search Toolset; verify actual enabled plugins, compatible authorized provider and index coverage |

Evidence labels: **observed** = target execution and actual readback; **source-supported** = external/official source or native contract, no equivalent target execution yet; **proposed** = guidance or evaluation awaiting verification. For each tested recipe record engine version, OS, enabled plugins, host/client, map or fixture, test outcome and remaining limits. A structural check is not a behavior test. Never downgrade local safeguards: layout-aware input, scoped ownership, asset licensing, no unrelated save or discard, no unowned PIE stop, no arbitrary editor restart or publication. Client-specific adapters live in references; if unavailable use authorized GitHub/host read or report limitation.
