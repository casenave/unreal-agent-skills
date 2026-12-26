# Web/Wasm/WebGPU shipping build (UE 5.9 observed)

Use before building, staging, serving or debugging a Web/Wasm/WebGPU package. Discover the installed engine's Wasm platform, native web skills, `BuildCookRun` help and existing web tools; reuse them instead of reimplementing serving, validation or compression. Observed on UE 5.9, Chrome 159 and NVIDIA Ampere WebGPU; re-verify versions, toolchain and paths.

## Isolated build and evidence

- Work in an isolated project copy with separate staging/archive directories; keep the original project, editor, Content/Config, saves and prior archives untouched. Record baseline hashes and user-save hash/mtime; adapt only copy config needed for startup map/game mode/page title/start mode. Verify no other RunUAT/UBT/compiler/cook/editor-Cmd process is active before launching; never kill an unrelated editor.
- Use supported `BuildCookRun` with explicit project, `-platform=Wasm`, Shipping config, map, staging/archive paths, pak/iostore options and headless cook options. Treat exit code, log and artifacts as separate checks. Use engine-provided `check_stage.py`, `serve.py`, `webdoctor.py` and `release_scan.py` where available (discover their current paths/schemas; do not copy engine tools into this skill). Inspect first root-cause error; preserve inherited evidence versus new measurements.
- Record phase durations, cooked packages, errors/warnings, stage file count/bytes, hashes and known stock-engine warnings. A stock engine font path inside a cooked container is a recorded warning, not a project asset finding.

## Measured phases and fast-dev loop

Observed on one UE 5.9 Wasm Shipping project (not a universal guarantee):

| Run | Wall (s) | Build | Cook | Stage | Package/Brotli | Archive | Notes |
|---|---:|---:|---:|---:|---:|---:|---|
| Full clean build | 1476.2 | 941.44 | 123.66 | 7.69 | 399.02 | 0.32 | 944 packages; 57 stage files / 375,804,024 B; 0 errors, 1 benign Emscripten warning |
| Incremental same isolated copy | 471.9 | 2.62 | 57.69 | 5.66 | 401.80 | 0.33 | 945 packages; 0 errors, 0 warnings |

- Reusing the isolated build cache cut wall time from ~24.6 to ~7.9 min, but the package/Brotli phase stayed ~400 s (~85% of the incremental run). Keep final package verification and do not equate a compiled/cooked stage with a validated web release.
- **Untested fast-dev hypothesis:** skip or defer final Brotli packaging, or serve an uncompressed/gzip staging path during iteration only if the host, loader and service worker path is proven with `webdoctor`, integrity hashing and a real browser smoke. Measure wall time, then still validate the final compressed release artifact. Investigate supported platform/packaging options; do not hand-edit cook outputs. No speedup or host compatibility is claimed before that test.

## Mobile WebGPU sky/background

- Unreal intentionally disables the global `SkyAtmosphere` pass on mobile rendering paths. Both WebGPU tiers (`SP_WEBGPU_ES3_1` forward and `SP_WEBGPU_ES3_1_DEFERRED` deferred) use mobile shading; a level with `SkyAtmosphere`/`SkyLight` but no sky dome rendered a black background while buildings, characters, UI and shadows were correct. This was not a shader/cook/WebGPU error. Confirm against installed engine source/logs and consult the native material skill first; keep the fix native and durable in source assets, not only staging.
- Working UE 5.9 recipe: create or reuse an owned opaque two-sided Unlit material whose Emissive is `SkyAtmosphereViewLuminance + SkyAtmosphereLightDiskLuminance` (light index 0) through Add. Add a large non-colliding, non-shadow-casting dome beyond fog cutoff (observed `/Engine/BasicShapes/Sphere`, scale 1000, Z 500) and keep the original `SkyAtmosphere`/`SkyLight`. Save material and map in the source project; reload/readback actor, material, collision, shadow and dirty-package state. Discover actual expression classes, pins and properties through live schemas; names may differ across UE versions.
- Idempotent apply pattern that worked on both an isolated copy and the source project: back up the map; load the exact owned material or create it only if absent; if present, delete its material expressions and rebuild the graph; find the owned actor by stable label or spawn only if missing; set label/transform/mesh/material/collision/shadow/render flags; recompile and save exact assets; save the map; return compact readback with dirty map/content lists. Material/map bytes can differ slightly between live-editor and headless-parent saves. Generic Python shape (placeholders; not runnable without live discovery):

```python
mat = load_asset(MAT_PATH) or create_asset(MAT_PATH)
if existed: MaterialEditingLibrary.delete_all_material_expressions(mat)
# create/connect the atmosphere expressions, recompile, save owned material
actor = find_by_label(ACTOR_LABEL) or spawn_dome()
# set transform, mesh, material, NoCollision, cast_shadow=false, save map
assert not dirty_owned_packages()
```

## Validation gates

- Cook logs should show both forward/deferred shader platforms for a new/modified material. Run stage check, `webdoctor` and release scan; serve the exact validated stage.
- Chrome validation is sequential; follow the browser smoke procedure in `gameplay-testing` and pixel comparison in `visual-review`. Verify both tiers when cooked: ready/tier line, zero page/request/console errors (Windows Chrome `powerPreference` warning is benign), sky RGB/near-black metrics, HUD, mapped-key movement, Escape pause and click Resume with distinct captures. Check desktop non-regression at a fixed pose before/after; report an editor desktop capture as editor evidence, not a packaged Windows build.
- Record what was not tested explicitly (for example browser quest/portal/save end-to-end, audio, Firefox/Safari/mobile, controlled performance, cache-upgrade profile). Browser rAF samples are observational, not a benchmark.
