# UIAudio agent prompt

Read shared skills on demand: `ui-authoring`, `audio-authoring` (only triggered references).

Task: produce native `{{SCOPE}}/WBP_C09_HUD` exposing public function `SetQuestStage(int)` updating visible text for 0 initial, 1 find relic, 2 return, 3 complete; and native `{{SCOPE}}/MS_C09_Ambience` (MetaSoundSource, or SoundCue only if native support is verified) reusing existing audio. Provide exact CreateWidget/AddToViewport and `OnQuestStageChanged` dispatcher binding instructions via `Integration/BP_C09_HUDController` (`CreateDelegate`, initial `SetQuestStage`, no Tick) plus audio placement/autoplay instructions. Compile and validate both, save/reload. No circular dependency and no Gameplay edits; integrator authors the persistent helper. Audio `is_playing=True` is not proof of audible quality; do not claim unlistened audio quality. Do not edit maps or other scopes.
