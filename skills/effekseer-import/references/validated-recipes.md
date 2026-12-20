# Validated recipes and retained workflow evidence

Historical procedures and observations retained from the original skill. Project names, paths, versions and tool names below describe the tested environment, not universal requirements. Discover current capabilities before reuse; unverified runtime limitations remain open.

Use asset-licensing first. Shared root on the Windows host running Unreal: %LOCALAPPDATA%/UnrealAssetLibrary. Run installation/conversion on that host; do not assume the client has the same filesystem. Install-Effekseer.ps1 -Project <uproject> verifies engine build and cached plugin, never overwrites. Restart target editor only with permission. Convert-Effekseer.ps1 -Id <verified GitHub cache ID> checks CC0 and hashes, converts efkproj with portable 1.80.8. In target editor use runpy.run_path on scripts/import_effekseer.py and call import_collection(collection, folder) with derived directory name and unique /Game folder. Textures first, then effects; verify references and receipts. Never change unrelated levels. For runtime create shared EffekseerSystemComponent with all 15 native material defaults assigned explicitly; use isolated lab. Stop then activate(False) for emitter restart. Verify actual PIE rendering, stop own PIE. No claims of cross-project runtime validation without testing.


## Validated workflow and runtime caveats (2026-12-17)
UE 5.9.0 BuildId 61469031, Effekseer 1.80.8, source commit 373fa5a35df924209595fe068fdc53ee75d08bdc. Use verified archive, no overwrite. CC0 AndrewFM01 source commit b5700082b49bc5f919610880dafddc90211a9a4e; verify Git LFS payloads, preserve relative Texture paths, import 25 textures before 15 effects. Check all resource arrays for nulls. Receipt repeat checks signature and asset existence; partial import is not automatically rolled back.
Assign all 15 native material instances explicitly on the shared system: Opaque, Translucent, Additive, Subtractive, Modulate, DistortionTranslucent, DistortionAdditive, each normal and DD, plus Lighting. Missing defaults caused AssignMaterials assertion. Explicitly link emitter to system. Stop, set looping, activate(False), wait a tick, verify Exists; activate(True) was unreliable.
E8Probe independently validated install/convert/import and repeat, 40 assets, zero import errors. Standalone GPU scene shows reference cube but no laser even with fixed camera, floor, movable light and rotated emitter. E8 remains open: inspect runtime initialization, delayed Play/Exists, material/shader availability, bounds and multiple effects. Do not claim standalone or packaged rendering is validated. Do not modify WorkflowImageGen or Hangar to fix E8Probe.

## Continuous improvement
If this workflow reveals a reproducible improvement, obsolete instruction or avoidable failure, read the `skill-maintenance` skill and follow its evidence and contribution protocol. Do not edit the deployed checkout directly.

## Integration selection
For newly authored effects consult niagara-authoring before choosing a plugin-dependent path. Retain the verified Effekseer cache and converters for existing effects; do not silently migrate or remove them. Compare equivalent visible effects and triggers in a scoped test, then measure performance separately. A packaged or standalone effect still needs its own visibility test; previous E8 limitation remains open.
