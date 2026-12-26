# Compatibility and evidence

Historical target: UE 5.9 native MCP. Local clients can read the library through configured discovery paths; remote clients can discover shared capabilities through AgentPluginToolset when available. Host topology and deployment branch are configurable. Do not copy upstream plugins, add MCP servers, or expose ports. Native skills are separate from our repository and may differ by project/plugin/engine version.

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

T08 web delivery closure, observed limits and the undefined C01-C07 handoff are recorded in [T08 closure](t08-closure.md); web packaging/testing details are in the routed references of `packaging-deployment`, `gameplay-testing`, `visual-review` and `unreal-mcp-workflow`. C01-C09R evidence, the portable orchestration kit (`prepare_run`/DAG/group/lock helpers), C09 initial PARTIAL (instrumentation-only HUD binding) resolved by C09R (persisted `BP_C09_HUDController`, fresh reload PIE runtime PASS with explicit T08-overlay and unlistened-audio limits) are recorded in [C09 adaptive orchestration](c09-adaptive-orchestration.md).

## Conditional reference access (read-only verification, 2026-12-24)

The connected UE MCP advertises AgentPluginToolset.GetCapabilities output with instructions and sourceDirectory; the deployed 25 shared skills were listed. The existing FileSystemToolset.ReadTextFile returned the complete skill-routing.md reference from that sourceDirectory, confirming on-demand shared reference reading without an additional MCP. Engine AgentSkillToolset.GetSkills schema provides instructions only; neither discovery service guarantees annex text automatically. This read-only check was performed against a deployed library whose coordinator differs from the PR 36 head, so it does not establish that the updated branch has been deployed. The Windows fixture verifies physical files and junctions; OpenCode runtime loader behavior still requires fresh-client verification.
