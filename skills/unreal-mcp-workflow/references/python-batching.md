# Editor Python and batching (UE 5.9)

## Verified local method (December 2026)

The native PythonScriptingTools toolset has read_me and symbol lookup; discover its real qualified name. Its execute_python accepts Python code, evaluates the final expression, supports top-level await and a fully qualified internal await call_tool(name, **arguments). Imports belong at the top; print goes to editor logs rather than the result. Recheck all current contracts. Use native Python to aggregate data and internal tool calls; return JSON-compatible summaries; yield cooperatively in long loops. Do not block the game thread with sleep, networking or process calls. For large batches, write a script to an authorized project-side location only if necessary, inspect it and its side effects, and use short bounded execution slices.

Observed on the 19 December 2026 UE 5.9 test setup: 20 individual lightweight calls took 31.193s; 1,000 internal ListWorlds calls took 3.945s motor time and 6.061s total; a mixed read of 344 internal calls took 2.832s total. These are isolated lightweight measurements, not guarantees for import, compile, render, or mutation. Python 60s and 90s succeeded; 120s failed with uncertain engine completion. Aim at most 60s per invocation and split expensive work with margin. No universal ceiling is asserted. Start captures at 640x360 or 1024x576. See visual-review for actual image transport.

## Mutation visibility: readback is not proof of render (verified 2026-12-20, UE 5.9)
Observed while polishing a generated site: toolset parameter writes (SetVectorParameter /
SetScalarParameter on MaterialInstances, intensity/exposure writes on existing light actors)
persisted and read back correctly from the asset, yet repeated viewport captures showed the OLD
appearance. In-place edits of struct lists returned from get_editor_property (e.g.
vector_parameter_values entries) are silent no-ops. What DID refresh the render: asset-level
changes (new/reimported textures, new MaterialInstances, mesh slot reassignment via
StaticMesh.set_material) and destroy+respawn of actors (lights, volumes). Practical rule: after a
visual mutation, verify with a fresh capture; if unchanged, prefer respawn/new-asset over repeated
property writes, and never conclude a fault from readback alone.

## Pattern (conceptual; confirm schema)

- Inspect current world and query actor inventory through the editor actor subsystem.
- Return count, class histogram and a bounded list of outliers instead of serializing every actor.
- If additional native calls are needed, await them by fully qualified name, collect per-item success/failure, and return a small result.
- For changes, compute a dry plan, recheck preconditions, apply scoped mutations, verify readback. Save only explicitly intended packages; do not assume return value proves a mutation.

Official contract: https://dev.epicgames.com/documentation/unreal-engine/using-python-with-ai-agents-in-unreal-engine?application_version=5.9 . The live schema takes precedence over examples. No new runtime tests were run for this migration.
