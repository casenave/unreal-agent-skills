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
