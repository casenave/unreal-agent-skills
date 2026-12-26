# Web/packaged visual parity (T08.13b/T08.14 observed)

Use when comparing a Web/Wasm/WebGPU build or packaged frame with editor/desktop views, or diagnosing target-only rendering differences. Preserve camera pose, FOV, aspect, resolution, exposure, capture method and world state; record renderer/build origin and whether pixels actually reached the model. Metadata and file paths alone are not visual evidence.

## Target-only black sky case

- In T08.13 the WebGPU builds booted with zero WebGPU errors and correct buildings/characters/UI/shadows, but the background was black. Fixed-pose pixel checks showed sky mean RGB ~1.05/0.45/0.22 (forward) and 1.16/0.53/0.30 (deferred), with **99.21% / 99.05%** pixels near-black. The cause was mobile rendering excluding global SkyAtmosphere, not a missing/bad capture; diagnose from engine source plus actual pixels, then fix the native source asset.
- After adding the native Unlit sky dome (see packaging-deployment web shipping), clean sequential captures were sky mean RGB **105.60/127.08/132.61** forward and **104.35/125.45/131.19** deferred, **0%** near-black in both. Public URL captures were **105.67/127.12/132.64** forward and **104.42/125.50/131.23** deferred with 0% near-black. Keep the sky region/threshold definition and raw measurements with the captures.
- Desktop non-regression at a fixed PlayerStart pose (1280×720 before/after, camera restored): sky mean RGB **126.11/137.66/127.83** before and **126.15/137.77/128.20** after (near-black 0.39%→0.44%), visually unchanged. State that this is editor-game-view evidence; a packaged Windows desktop build remains **NOT TESTED** unless launched.

## Evidence and limits

- Capture before/after at matching pose and inspect actual images; verify movement/pause/resume frames have distinct hashes, check HUD text/readability and lighting/building/persona consistency, and discard concurrent-focus captures rather than treating them as defects.
- Record what is observational: browser rAF samples (e.g. T08.13b clean medians ~10–15 ms) are not a controlled Shipping benchmark. A visual fix is not a performance claim.
- Keep scope explicit: Chrome + one GPU/OS was tested; Firefox/Safari/mobile, audio, full quest/portal/save browser flows and cache-upgrade visuals were not tested. Mark NOT TESTED instead of inferring parity.
