# Gameplay agent prompt

Read skills: `gameplay-authoring`, `gameplay-testing` (plus triggered references).

Task: produce native `{{SCOPE}}/BP_C09_Quest` and, if needed, `{{SCOPE}}/BP_C09_Relic`. Simple overlap quest: start overlap activates, collecting relic sets 2, returning to start completes. Expose integer `QuestStage` 0/1/2/3 (0 initial, 1 active, 2 relic acquired, 3 complete) and UI-readable events/properties; avoid Tick if possible; pawn overlap collisions. Provide exact placement/binding instructions, compile Blueprint, verify graph and save/reload. Add a visual NPC at start if an existing asset is available; no complex animation. No Python runtime gameplay. Do not edit maps or other scopes.
