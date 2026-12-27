# Image transport adapters

Read this only when the client's normal MCP image delivery is inadequate. The shared skill defines the acceptance criteria; no adapter may replace the actual render with a generated picture or claim to see unseen pixels.

## Capability selection

1. Inspect the returned MCP image blocks and the model's actual vision support. Use direct delivery when supported. Do not paste base64 as text.
2. If a valid image block cannot reach vision at full resolution, resize it with a supported, trusted image library (preserve aspect ratio, use area averaging for downsampling; avoid cropping unless explicitly requested). For PIE prefer native CaptureGameViewport with maxResolution.
3. If the image is saved on the remote Unreal host, use an authorized file transport or the MCP image response; a server path is not a client-local path. Do not expose a new public endpoint.
4. If the model is text-only or the transport fails, report visual validation not performed. State what was checked independently (metadata, logs, geometry); an image filename is not visual evidence.

## Verified direct delivery (UE 5.9, 2026-12-19)

- A vision-capable Hermes session with the native Unreal MCP received `CaptureEditorViewport` 1526×862 PNG and `CaptureGameViewport` 900×509 PNG as attached images in the tool result and inspected the actual pixels directly. Multi-view captures (aerial, ground, close-ups) showed the expected pose changes. No separate vision tool or image file forwarding was needed.
- When the client exposes the MCP image block as base64 data without attaching it, decode it to a temporary file and pass that file to the client's own image input; keep originals out of the shared skills checkout. A server path is not a client-local path, a URI is not the image, and base64 pasted as text is not visual evidence.

## Client with a local shell (OpenCode, Pi, or another harness)

Discover which MCP result blocks the client exposes and whether its currently selected model can consume image attachments. Prefer the native image block. If bytes are accessible but too large, use an available local image library (e.g. Pillow) to verify and resize a temporary copy, then pass the image using the harness's actual image input. Do not require Pillow, a shell, or a specific attachment command if unavailable. Preserve the original and do not write into the shared skills checkout. This path is a proposed portable fallback; end-to-end forwarding in OpenCode/Pi has not yet been verified.

## ChatGPT tool orchestration

See [ChatGPT capture recipe](chatgpt-capture.md). This is an optional client-specific implementation of the same procedure. Discover the current connector/tool schema; tool names and image content fields may differ between versions.

## Reading references remotely

These references are relative to the visual-review skill directory. Read through the local file loader if accessible; otherwise fetch the matching revision from the configured source repository using an available GitHub connector, or read the specific file on the Unreal host through an authorized MCP file/shell tool. GetCapabilities may expose only SKILL.md, not supplementary files. If the reference cannot be reached, keep the core workflow, and report any transport limitation instead of guessing.

## Bounded multi-view review (observed UE 5.9, T09)

A single multi-image result exceeded a client's context/output budget. Individual native offscreen Capture requests at the same explicit camera with 640×360 output delivered actual PNG image blocks and could be inspected. Use small batches or one image per call when transport fails; preserve originals and camera metadata, request higher resolution only for specific detail. Offscreen results remain diagnostic, not equivalent to temporal viewport/PIE fidelity. Do not infer a visually approved palette from a successful capture request alone.
