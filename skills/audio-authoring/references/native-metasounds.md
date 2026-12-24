# MetaSounds: reusable procedural audio (UE 5.9)

Owner: audio-authoring. Read [native authoring rules](../../unreal-mcp-workflow/references/native-authoring-playbook.md) for asset ownership, scoped edits, batching and readback. This is documented architecture + verified *tool catalog*, **not live-validated audio**.

## Compose an audio asset hierarchy

1. Inventory source recordings, existing MetaSound Sources/Patches, presets, SoundClasses/Mixes, Submixes, attenuation and concurrency assets. Use licensed SoundWaves for captured sounds; prefer reusable MetaSound Patch for DSP/variation and MetaSound Source for playback. Create child presets for tuning rather than duplicating graph topology.
2. Declare gameplay contract: trigger (start/stop/retrigger), named graph inputs, parameter ranges, optional interface, random seed/weights and output format. Build sample/Wave Player chains, random selectors, modulation or synthesized DSP as appropriate; provide stable parameters for Audio Components or gameplay events. Do not equate randomization with deterministic network sync.
3. Spatialize at playback with Audio Component/attenuation settings (distance curves, occlusion, priority and virtualization), not by assuming each MetaSound graph owns world location. Route categories into SoundClass/Submix and use Audio Modulation/control buses where supported for snapshot/ducking and dynamic mixing. Set concurrency caps and cost budgets.
4. MCP UE 5.9 catalog: `MetaSoundToolset.MetaSoundDiscoveryToolset` (FindNodeClasses, DescribeNodeClass, interfaces/types/pages); `MetaSoundInspectionToolset` (DescribeGraph, nodes/connections/defaults); `MetaSoundAuthoringToolset` (source/patch builders, presets, AddNodes/Connect/SetDefaults, BuildToAsset, CommitBuilderToAsset). Batch mutators accept lists. Select/verify page explicitly, inspect pin directions despite permissive type-only connection checks, and read back output edges. Builder attachment shares editor state; do not overwrite concurrent edits. BuildToAsset creates a *new* asset; CommitBuilderToAsset persists an attached builder.
5. For gameplay, use Blueprint audio components and parameter/event bridges; check whether parameters are set before play or can update during playback. Event listeners and sequenced music need explicit lifecycle and stop behavior. Verify graph, active asset, event path, voice/concurrency limits and actual audio capture/listen evidence at first production use. Logs do not establish sound quality.

## Observed production contracts and limits (T08.10/T08.10.1)

Markers: **V** verified contract/readback, **O** session observation, **R** recommendation.

- **Audio sources (R):** for realistic environmental audio prioritize quality recorded samples from repositories such as OpenGameArt, Freesound, Sonniss, Fab, Pixabay and Kenney. Do not synthesize artificial WAV placeholders unless explicitly requested or justified by the artistic direction. Prefer targeted downloads over multi-GB collections, verify licenses per asset, and for long recordings consider compressed size, streaming, memory and target-platform constraints.
- **Cycle failure (O):** `WavePlayer.OnFinished → Random.Get → WavePlayer.Play` introduced a graph cycle that could be saved but failed runtime compilation. Validate MetaSound graphs in PIE and inspect `LogMetaSound`; successful `BuildToAsset` is insufficient.
- **Working variation (O, this case):** random selection and pitch variation on `OnPlay` with a looping Wave Player worked. Do not generalize this workaround into a prohibition of all continuous randomization; prefer supported native trigger-repeat and variation mechanisms where verified.
- **Asset replacement (O/R):** `BuildToAsset` failed when the target asset already existed. Replace owned assets safely by preserving references and verifying the rebuilt asset and dependents; do not overwrite shared or unauthorized assets.
- **Quality (R):** playback state does not establish perceptual quality. Require listening validation where possible; avoid excessive gain and verify clipping and mix balance.

Official: [MetaSounds overview](https://dev.epicgames.com/documentation/unreal-engine/metasounds-the-next-generation-sound-sources-in-unreal-engine?application_version=5.9). Cross-owner: gameplay-authoring for the triggering mechanics, cinematic-authoring for sequence timing, performance-profiling for runtime voice budget.
