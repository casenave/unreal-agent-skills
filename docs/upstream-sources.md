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
