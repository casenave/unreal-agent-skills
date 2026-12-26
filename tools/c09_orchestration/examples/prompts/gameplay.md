# Gameplay agent prompt

Read shared skills on demand: `gameplay-authoring`, `gameplay-testing` (only triggered references).

Task: produce native `{{SCOPE}}/BP_C09_Quest` and, if needed, `{{SCOPE}}/BP_C09_Relic`. Simple overlap quest: start overlap activates, collecting relic sets 2, returning to start completes. Expose integer `QuestStage` 0/1/2/3 (0 initial, 1 active, 2 relic acquired, 3 complete), `OnQuestStageChanged` dispatcher and UI-readable properties; avoid Tick if possible; pawn overlap collisions with enough coverage for real movement. Provide exact placement/binding instructions for `Integration/BP_C09_HUDController` (BeginPlay CreateWidget/AddToViewport/bind dispatcher via CreateDelegate/initial SetQuestStage, no Tick), compile Blueprint, verify graph and save/reload. Add a visual NPC at start if an existing asset is available; no complex animation. No Python runtime gameplay and no manual `SetQuestStage` calls to simulate progression. Do not edit maps or other scopes.
