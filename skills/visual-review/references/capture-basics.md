# Initial workflow


Read native SceneCaptureDiagnosticsSkill. For editor artwork use ListEditorViewports and CaptureEditorViewport with bShowUI=false; preserve exact camera, aspect ratio and world metadata. CaptureGameViewport is for PIE. Capture (offscreen) does not reproduce temporal history and camera-specific postprocess; use only for diagnostic views, never present it as a faithful editor capture. CaptureEditorViewport may produce a 5+ MB PNG and forwarding can fail. Use the image transport available to the active client: prefer native MCP image blocks; otherwise use a verified accessible file or validated resizing pipeline preserving the original pixels and aspect ratio. Read [image transport adapters](image-transport.md) only if direct delivery fails or capability is uncertain. If no vision is available, report visual validation as not performed. For asset thumbnails use CaptureAssetImage and forward image content directly. Report path, observed camera, warnings and visual observations; no image received means no visual validation. Do not change camera or scene permanently for a capture without need.

## Validated gameplay capture and recording (phase D, 2026-12-16)
For PIE, use SceneCaptureToolset.ListWorlds to discover the actual PIE world (not Editor), then CaptureGameViewport({world:{refPath:...},maxResolution:768}). This directly returns a scaled real framebuffer, typically 768x368 in this setup; no PNG resize workaround needed. Forward image content to vision, check metadata path=GameViewport and warnings. ListViews separately gives the player camera pose; framebuffer metadata alone does not establish a synchronized pose. Editor capture bShowUI=false can still show light/actor sprites; do not call it overlay-free. Use the image transport reference only when needed.
For short recordings use StartViewportRecording({options:{source:"GameViewport",world,maxResolution:640,frameRate:12,maxDurationSeconds:20}}), apply gameplay inputs, then StopViewportRecording({recordingId}). Check returned filepath, duration, frameCount, droppedFrameCount, warnings and file existence. Native MP4 recording verified: 15.8 s, 640x306, 190 frames, zero dropped, 529236 bytes. MP4 is on Windows under Saved/Recordings, not automatically available to vision. Frame extraction/analysis is not yet validated; ffmpeg/ffprobe absent from PATH during test. Prefer sequential native captures until a frame decoder and transport are verified. No render timing inference from capture or recording FPS.

## Capture reliability pitfalls (verified 2026-12-20, UE 5.9)
Three failure modes observed while validating a generated industrial site; each caused a wrong
"missing geometry" conclusion until cross-checked against engine data:
1. Hidden or backgrounded Level Viewport: CaptureEditorViewport then fails with an explicit error
   naming the viewport state. Call ListEditorViewports and check bIsVisible before capturing; ask
   for the tab to be brought forward instead of treating the failure as a scene problem.
2. Offscreen orthographic Capture is not a visibility ground truth: BaseColor offscreen captures
   omitted actors whose transforms, meshes and bounds were verified correct in engine data. Use
   offscreen captures only for color/depth diagnostics; confirm visibility with CaptureGameViewport
   (PIE) or a second CaptureEditorViewport pass before concluding anything is missing.
3. Asynchronous primitive registration: actors or ISM components spawned moments earlier can be
   absent from the first capture frame. Re-capture after one idle pass (or after any subsequent
   editor action) before concluding an actor does not render.

## Fixed-pose regression captures (R, T08.11)
For focused material or visual regression checks, capture fixed-pose before/after views. Keep camera pose, viewport settings, FOV, aspect, exposure, time-dependent effects and other relevant rendering conditions comparable; change one condition deliberately if investigating it. PIE screenshots can contain HUD overlays and dynamic actors: distinguish those from controlled visual comparisons, and pair screenshots with structural and semantic validation (mesh/material identity, bounds, counts or other state evidence) rather than relying on pixels alone.

When repositioning the editor camera for captures, UnrealEditorSubsystem.set_level_viewport_camera_info
takes a Rotator in (roll, pitch, yaw) order; compute yaw/pitch from the camera-to-target vector so
the subject stays framed, and keep the pose change temporary when the user's view matters.

