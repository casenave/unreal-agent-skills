# Web/Wasm GitHub Pages and subpath release (UE 5.9 observed)

Use only with explicit publication permission. Inspect the existing repository, workflow, loader, service worker and cache manifests first; extend that pipeline instead of inventing another deployment or cache layer. Observed on a UE 5.9 static Wasm stage published under a GitHub Pages subpath and validated in Chrome 159.

## Reuse and publish payload

- Start from a validated Shipping stage and hash every payload file. Reuse the existing workflow, `sw.js`, loader and `wasm-cache.json`/`wasm-manifest.json` mechanism. Publish under the repository subpath (for example `/<repo>/`) with `.nojekyll`; verify relative URLs/scope and that no debug files, saves, secrets or source assets enter the public tree.
- GitHub Pages cannot provide COOP/COEP/CORP host headers. Enable the existing service-worker isolation path (observed `sw.js?isolate=1` selected by the loader/meta flag `ue-sw-isolation=1`) and verify in a fresh Chrome profile: `crossOriginIsolated=true`, `isSecureContext=true`, `SharedArrayBuffer` available, registration scope/active controller under the subpath, and cache name/keys. Do not infer isolation from a meta tag or manifest alone.
- Respect GitHub file limits before pushing: hard 100 MiB per file, warning at 50 MiB. Publish large containers through the existing manifest `"parts"` mechanism: observed a 180,196,176-byte `.ucas` split into 3 parts ≤ 67,108,864 bytes, each with its own SHA-1, while `wasm-manifest.json` kept the whole size/SHA-1; the service worker downloaded and joined the parts and verified the whole SHA-1. Do not publish the unsplit `.ucas`; HTTP 404 for it is expected. Restore a large `.wasm` in CI from its `.wasm.br` with size/SHA-1 verification (observed 149,705,431 bytes restored from 27,547,180-byte Brotli). Never commit a file above the hard limit; inspect tracked count and largest blob before push.
- Verify host encoding/decompression behavior rather than assuming Brotli headers: Pages served the `.wasm` with gzip; `webdoctor` decoded the body and matched its SHA-1. Local simulation should cover both no custom encoding/headers and the public host path.

## Byte integrity, cache and rollback

- Add `.gitattributes` `Wasm/** -text` (or equivalent path) so Git does not normalize line endings in binary payloads. Check `git check-attr text` reports unset, verify a fresh clone matches all payload files byte-for-byte/SHA, and verify the public URL with hash checking (`webdoctor --hash-containers` all passed 27/27; joined parts SHA-1 and decoded wasm SHA-1 matched).
- Cache keys must be versioned by content identity (`?v=<sha1>&part=N&parts` observed) under a subpath-scoped cache name; verify keys after a real public load. A fresh profile was tested without legacy keys; pruning or upgrading an existing browser profile with an old cache key remains untested.
- Run release scan on both stage and committed repo, preserve provenance/NOTICES (licensed assets, engine fonts/FreeType notices) and document stock-engine warnings. A local `.br` scan may be skipped when the scanner lacks Brotli; scan the restored uncompressed stage and state that limitation. No secrets, saves or debug artifacts in public.
- Keep the previous version recoverable through normal Git history. Rollback = revert the publication commit with a normal review/push and let the workflow redeploy; no force push. Verify workflow conclusion, Pages deployment state/URL and unchanged old commit history; do not claim tags not created. No itch.io or other upload without explicit permission.

## Validation evidence

Validate local subpath simulation (without host headers/Content-Encoding and with the whole container 404) using `webdoctor` plus real Chrome Forward/Deferred sequential smoke, sky/HUD/input/pause captures; then repeat on the public URL. Report NOT TESTED items explicitly (browser quest/portal/save end-to-end, audio, Firefox/Safari/mobile, packaged Windows desktop, cache-upgrade profile, controlled performance). See `gameplay-testing` for browser smoke sequencing and `visual-review` for pixel parity.
