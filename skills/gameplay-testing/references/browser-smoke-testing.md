# Browser/WebGPU smoke testing (Chrome, UE 5.9 observed)

Use for a packaged or locally served Web/Wasm/WebGPU build. This supplements PIE gameplay testing; it does not replace full gameplay acceptance. Discover browser tooling and its actual image/log capabilities before promising evidence.

## Sequential runs and focus/pointer lock

- Run **one** Chrome window/profile at a time. Concurrent hidden/offscreen runs in T08.13b stole focus and pointer lock between windows; the resulting Resume-click failure and thrown rAF timings were test artefacts, not build defects. Discard those runs explicitly (`_discarded_concurrent_focus`) and repeat sequentially.
- After a failed pause/resume, rerun a targeted probe on the same URL rather than changing game code. In T08.14 the first public Deferred run missed the Resume click, while a targeted sequential Deferred probe confirmed pointer lock resumed and HUD returned; keep both facts in the report.
- Record browser version, GPU/WebGPU adapter, viewport, URL, profile type (fresh versus pre-existing/upgrade), tier query/selection and the console tier line. Confirm `crossOriginIsolated`, `isSecureContext`, `SharedArrayBuffer` and WebGPU availability; for a subpath service-worker build also check registration scope/controller.
- Use a fresh profile for first smoke. A pre-existing profile with old cache keys or cache pruning is a separate **NOT TESTED** upgrade case unless actually exercised.

## Minimum behavior sequence

1. Wait for the page cover and click it (`Ready: click to play`), then the title/start action (`Begin New Adventure`); verify the HUD objective, counters and minimap from text/capture, not only a canvas present.
2. Hold the configured mapped movement keys for measured durations and verify visible movement via distinct captures/hashes. Respect the active keyboard layout (for example AZERTY Z/Q mappings); do not assume W/A.
3. Press Escape to open the pause overlay; resume by clicking Resume (a second Escape did not resume in the observed web probe). Verify HUD/pointer lock are active again.
4. If both Forward and Deferred tiers are cooked, run each tier sequentially. Check the tier log line matches the requested tier; verify zero page errors, failed requests and console errors, and classify benign warnings (Windows Chrome `powerPreference` warning observed).
5. Capture pre-action, HUD, movement, pause and resumed states; record PNG hashes to prove captures are distinct and inspect actual pixels as well as logs. Sky/target-only visual parity is checked with visual-review; do not equate an all-black background with missing geometry or UI.

## Limits and honest status

- A successful boot/HUD/input/pause smoke is not proof of full quest, portal, chest, save/OPFS or audio behavior. In T08.13 automated walking without mouse-look/teleport did not focus the quest NPC/chest; mark those flows **NOT TESTED** in browser and cite any separate PIE/user evidence as inherited, not browser evidence.
- Browser rAF medians/P95 are observational only (T08.13 saw a ~1 s hitch; T08.13b reported medians ~10–15 ms in clean probes). Do not present them as a controlled performance benchmark.
- Record renderer/OS/GPU scope (observed Chrome 159 + NVIDIA Ampere WebGPU on Windows); Firefox, Safari, mobile devices, packaged Windows desktop and cache-upgrade profiles remain NOT TESTED unless run.
- Keep raw browser exports/logs and captures outside the shared skill repository; report sanitized paths, counts, hashes and actual observations. No publication or external upload is part of a smoke test.
