# UIAudio agent prompt

Read skills: `ui-authoring`, `audio-authoring` (plus triggered references).

Task: produce native `{{SCOPE}}/WBP_C09_HUD` exposing public function `SetQuestStage(int)` updating visible text for 0 initial, 1 find relic, 2 return, 3 complete; and native `{{SCOPE}}/MS_C09_Ambience` (MetaSoundSource, or SoundCue only if native support is verified) reusing existing audio. Provide exact CreateWidget/AddToViewport and QuestStage binding instructions plus audio placement/autoplay instructions. Compile and validate both, save/reload. No circular dependency and no Gameplay edits; integrator performs binding. Do not edit maps or other scopes.
