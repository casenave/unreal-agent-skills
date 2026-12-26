# UMG, Common UI and MVVM

- Prefer existing Widget Blueprints and native UMG hierarchy. Partition visual widgets, player input/focus routing, and game-state presentation. Inspect player controller, current focus ownership and existing UI stack before changes.
- Connected UE 5.9 catalog: `UMGEditor.WidgetBlueprintEditorSubsystem` for creating/editing widget trees and compilation; `MVVMToolset.MVVMToolset` for CreateViewModel, AddViewModelProperty, AddViewModelToWidget, CreateViewBinding and inspecting binding modes. Discover actual schemas and existing ViewModel configuration; do not guess property paths.
- MVVM: prefer typed change-notified ViewModel values and bindings to state sources over expensive polling or hard-coded widget casts. Confirm binding compilation, live updates and cleanup when widgets are destroyed/reinstantiated.
- Common UI: use only if enabled and helpful for layered screen routing, multi-device input actions and common focus/back-navigation; verify enabled plugins and native classes before authoring. No dedicated Common UI toolset was established during the registry inspection. Do not claim the plugin is available solely from an upstream recipe.
- Verify initial/empty/disabled/live states, gamepad and keyboard focus, input mode restore, resolution scaling and localization in owned PIE. In a packaged target recheck focus and input behavior where required.
- When authoring widget functions through Blueprint DSL, verify explicit `(else ...)` branches and true/false exec links (`FindNodes`/`GetNodeInfos`) plus runtime `visibility` readback; compilation alone did not catch a T08.8 branch bug that chained Visible then Hidden on one pin.

## Start screen, pause and camera initialization (O/R, T08.11)

Observed UE 5.9 failure: pausing the game immediately at startup, before the first camera and Animation Blueprint updates, left the start screen displaying an uninitialized camera pose. A successful alternative in that project was to keep the world running during the start screen, use a UI-only input mode to prevent player control, initialize the player camera and animation state, apply game pause only for the actual pause menu, and restore the gameplay input mode when starting or resuming.

This is one validated initialization pattern, not the only valid architecture. Validate start, continue, pause, resume, completion and restart flows with actual UI/camera state and input-mode readback; ensure UI-only mode does not leak player control and gameplay input returns correctly after resume or restart.

## Persistent HUD binding without Level Blueprint DSL (UE 5.9, C09R observed)

When a new map's Level Blueprint DSL path fails (`asset-load-failed` for `Map:PersistentLevel.<Map>`), keep the binding in an owned helper Actor Blueprint instead of PIE Python instrumentation. In a scoped Integration package: create a Blueprint with parent `Actor`, add a member object variable (`BlueprintToolset.AddObjectVariable` with `objectClass` = the widget generated class `..._C`), write `ReceiveBeginPlay` with Blueprint DSL, compile, save the Blueprint, then place the helper actor in the map and save only the map.

Validated DSL shape (external dispatcher handlers in another Blueprint are custom events without `:!signature`; `:!signature` is only for the Blueprint's own class chain):
```lisp
(event `self.ReceiveBeginPlay`
  (bind _hud_raw (`|CreateWidget` "/Game/.../WBP_HUD.WBP_HUD_C" (`GameplayStatics.GetPlayerController` 0)))
  (bind (_hud _ok) (cast `/Game/.../WBP_HUD` _hud_raw :!pure true))
  (if _ok
    (set `self.HUDWidget` _hud)
    (`UserWidget.AddToViewport` _hud 10)
    (bind _q_raw (`GameplayStatics.GetActorOfClass` "/Game/.../BP_Quest.BP_Quest_C"))
    (bind (_quest _qok) (cast `/Game/.../BP_Quest` _q_raw :!pure true))
    (if _qok
      (add `/Game/.../BP_Quest.OnQuestStageChanged` _quest (`|CreateDelegate` :!event `OnStage`))
      (`/Game/.../WBP_HUD.SetQuestStage` _hud (`/Game/.../BP_Quest.QuestStage` _quest)))))
(event `OnStage`
  (params (NewStage :type Integer))
  (if (`KismetSystemLibrary.IsValid` (`self.HUDWidget`))
    (`/Game/.../WBP_HUD.SetQuestStage` (`self.HUDWidget`) NewStage)))
```
No Tick or per-frame polling is needed. Compile with no errors, verify the widget variable and graph readback, save the helper package, then verify the map's **transitive** AssetRegistry closure includes the HUD package through the helper dependency. At runtime read the live HUD widget from the helper variable, not a Python-created substitute. If the reused T08 controller also shows its start screen overlay, report it as inherited behavior; do not edit T08 sources.

**Capture limit observed:** `SceneCaptureToolset.CaptureGameViewport` returned a warning that the UI over the viewport could not be captured and produced scene-only pixels. `SlateInspectorToolset.Screenshot` on the Unreal window ref (or a local window capture) captured the real Slate/UMG HUD; inspect the pixels for each state and retain the warning as a limitation. Do not claim HUD visibility from scene-only screenshots.
