# Compose skills by operation

Use this routing guide only for multi-domain tasks or uncertain routing. For simple tasks load the relevant specialist directly. Start live editor work with unreal-mcp-workflow; use game-production as the coordinator for complete playable slices, not for every edit.

| Need | Selective route | Handoff evidence |
|---|---|---|
| Source and integrate an asset | asset-discovery → asset-licensing → asset-import (if acquisition/import needed) | Candidate, license, source/hash, actual imported path and class |
| Material or skeletal adaptation | pbr-material-import or animation-retargeting after asset selection | Verified graph/skeleton, saved asset, rendered or temporal evidence |
| Landscape/river/water/terrain | pcg-world-generation → native-terrain-water; procedural-layout for Geometry Script | Native owner, splines/layers, graph contracts, compatibility and collision evidence |
| Physics/destruction/vehicles | gameplay-authoring → native-chaos-vehicles; niagara-authoring for visual effects | Native asset/constraint/vehicle setup, physics and gameplay tests |
| Environment or concept | art-iteration + asset-discovery; procedural-layout for parametric or relation-constrained layout | Scoped actors/assets, reference camera, actual before/after captures |
| Gameplay mechanic | gameplay-authoring → gameplay-testing | State contract, real input, expected/observed state delta |
| HUD, sound, effects | ui-authoring, audio-authoring, niagara-authoring or effekseer-import as needed | Trigger/binding, runtime behavior, actual visual/audio evidence |
| Cinematic | cinematic-authoring + visual-review; animation-retargeting if required | Sequence bindings, timing, sampled frames |
| Performance | performance-profiling after representative behavior is established | Repeatable scenario, baseline and measured deltas, quality checks |
| Delivery | packaging-deployment after relevant gameplay/quality checks | Target configuration, artifact, standalone evidence and gaps |

Arrows express dependencies, not mandatory rereads. Reuse already loaded current instructions and verified results within the same task. Load native domain skills and current tool schemas when entering a new operation. Read only the relevant reference files; do not recursively expand every cross-reference. If a specialist refers back to the coordinator, continue the current milestone rather than restarting planning.

Maintain a compact shared checkpoint: objective, authorized scope, project/world, owned assets, selected routes, verified outputs, outstanding acceptance criteria and next action. Pass actual asset paths/IDs, provenance, runtime state and evidence between stages; do not pass only prose claims. Recheck stale or concurrently changed state before mutation.

Choose capabilities additively: native tools, UnrealAssetLibrary when installed, other libraries and authorized providers may all participate in one workflow. No adapter is a provider whitelist. Route failures to the responsible specialist, then repeat the affected acceptance checks rather than restarting the entire pipeline. Use skill-maintenance only for a significant reusable lesson or reproducible failure.
