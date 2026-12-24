# Installation

The portable library is the entire `skills/` tree. Use your client’s documented skill loader or copy it to a supported discovery directory; no particular OS, model, host topology, asset library, or sync service is required. Native Unreal tools are discovered independently.

## Optional Windows deployment
Clone into any suitable directory on any host that needs this optional adapter. Close agents and Unreal before switching paths. Review existing skills against the canonical files first, including any extra skills. The installer previews by default; -Apply publishes ordinary files for Unreal and preserves previous installations. Local harness junctions may remain. Existing unrelated junctions are rejected. No asset cache or scripts are moved.

For physical Unreal skill publication:
```powershell
.\scripts\Install.ps1 -Targets Unreal
.\scripts\Install.ps1 -Targets Unreal -Apply
.\scripts\Test.ps1 -Targets Unreal
```
Default install/test targets exclude Pi. Pi remains opt-in via explicit -Targets Pi (or -Targets Unreal,OpenCode,Pi). Existing Pi junctions are not removed. Select only the targets you use. Restart harnesses and verify native skill discovery separately. Run scripts/Sync.ps1 to fast-forward a clean clone. Local edits through junctions affect their target directory immediately; do not edit there. Use a separate worktree/clone or repository connector for contributions. Backups must be reconciled before deletion. When using the UnrealAssetLibrary adapter, configure the Unreal Agent Plugin Toolset to find its library root. Historically, the original nine skills were reconstructed from MCP descriptions and instruction bodies; original file bytes and auxiliary resources were not verified. The shared skills now use capability-based instructions and optional client-specific references. Existing asset-library scripts remain on the Unreal host; they are not installed by this repository. Read skill-maintenance before contributing: deploy from the configured branch only, and use a separate worktree/clone or repository connector for topic branches and PRs.


## Configuration (optional)

Defaults preserve compatibility with existing Windows installations. To use different locations or a fork, create an ignored `deployment.local.json` beside README.md. See [example and adapter details](integrations/windows/README.md). Each deployment needs disjoint absolute paths, a distinct State directory and task name. Existing direct skills-root and nested junctions to the canonical or physical skills directory are accepted, for OpenCode and Pi; unexpected junctions are rejected. The test hashes the entire tree. Configured remote/branch must refer to a trusted checkout; sync pins the source on first successful use. To change it deliberately, review the old state and use a separate State directory. No changes are needed for existing defaults.

For arbitrary client IDs and paths, use the [generic destination registry](integrations/windows/README.md#generic-destinations-windows). The legacy defaults remain available for existing installations.

## Using the shared skills

Local clients read the skill directories through their existing discovery paths. A remote MCP client can discover and read SKILL.md with AgentPluginToolset.ListCapabilities/GetCapabilities; auxiliary references may need a separate authorized file read or GitHub fetch. Existing OpenCode/Pi junctions can point to UnrealAssetLibrary/skills, which must be a real directory; only install/test the Unreal physical deployment in that setup. Refresh discovery after synchronization and test the actual image/vision capabilities of the chosen model.

## Validation

GitHub Actions runs structural checks on pull requests and pushes to main. Run `./scripts/Validate-Skills.ps1` and `python scripts/validate_catalog.py` locally before contributing. These checks do not exercise Unreal or validate skill behavior.

## Automatic sync (each Windows computer)

Run in the existing deployment checkout on the configured deployment branch, as the same Windows account that uses Git and Unreal. First ensure interactive Git authentication works and the working tree is clean.

```powershell
git pull --ff-only
.\scripts\Sync.ps1
.\scripts\Install-SyncTask.ps1
.\scripts\Install-SyncTask.ps1 -Apply
```

The installer previews first, then registers UnrealAgentSkills-Sync with a five-minute repetition plus logon and requests an initial run. It runs only in the logged-in user session (including a disconnected session if still logged in), with limited privileges; no password is stored by this installer. Existing Git credentials must already work. The task avoids interactive Git prompts, refuses wrong-branch/dirty/ahead/diverged checkouts and syncs the configured remote branch only. No reset, stash or push is performed. It has a four-minute execution limit and ignores overlapping runs. A local exclusive lock also protects against simultaneous manual sync. Default status: `%LOCALAPPDATA%\UnrealAgentSkills\sync-status.txt` (one line overwritten each completed run). Event log: `sync.log` in the same directory (only updates, new/changed errors, and recovery; consecutive identical errors are not appended; rotates at 1 MiB, retaining one previous file). Existing log history is preserved. A stopped PC or logged-out user will not sync until the task can run again. Skill caches may need a new session.

```powershell
Get-ScheduledTaskInfo -TaskName UnrealAgentSkills-Sync
Get-Content "$env:LOCALAPPDATA\UnrealAgentSkills\sync-status.txt"
# Optional event history if the file exists:
Get-Content "$env:LOCALAPPDATA\UnrealAgentSkills\sync.log" -Tail 10
.\scripts\Install-SyncTask.ps1 -Uninstall -Apply
```

Use the agent bootstrap instructions in [docs/harness-bootstrap.md](docs/harness-bootstrap.md) to enable skill discovery and continuous improvement in each harness. Do not overwrite preexisting local instruction files.

### Hidden task window

The task uses the Windows Script Host (`wscript.exe`) and `scripts/Sync-Hidden.vbs` to start PowerShell without a visible console while waiting for completion and preserving its exit code. After updating from an older installer, rerun `.\scripts\Install-SyncTask.ps1 -Apply` to replace the existing task. The scheduled job still runs with the same limited interactive user and logs to the existing log file. If Windows Script Host/VBScript is unavailable or disabled by policy, report that limitation rather than weakening the policy; manual `Sync.ps1` remains available.

## Migration, if needed: physical Unreal skill directory

In a tested Windows UnrealAssetLibrary integration, AgentPluginToolset rejected an external NTFS junction (observed ListCapabilities warning). Use real files in the configured library directory, not a link. In the clean deployment checkout, run `.\scripts\Publish-Skills.ps1 -Install` (preview), then `.\scripts\Publish-Skills.ps1 -Install -Apply` and `.\scripts\Publish-Skills.ps1 -CheckOnly`. Close Unreal and local harnesses during migration to avoid file locks. First deployment preserves the original directory/junction at the printed backup location; Git remains canonical. Later sync calls stage and hash-check the whole tree, update the managed physical directory only if its current fingerprint matches the recorded manifest, and refuse local edits. No asset cache is copied from the repository. OpenCode and Pi can keep their existing links to the real Unreal directory. Reload sessions and verify MCP discovery after migration. Windows directory swap and actual MCP discovery must be tested on-device.

## Hermes Agent (Windows)

Hermes uses its native external skill directories, not an NTFS junction. Install the physical Unreal skill deployment first, then run:

```powershell
.\scripts\Install.ps1 -Targets Hermes
.\scripts\Install.ps1 -Targets Hermes -Apply
.\scripts\Test.ps1 -Targets Hermes
hermes skills list
```
The installer preserves existing external directories and does not change the default creation directory. If automatic configuration cannot parse the existing setting, review it manually with `hermes config get skills.external_dirs` and add the physical `%LOCALAPPDATA%\UnrealAssetLibrary\skills` directory without removing other entries. Hermes discovery was verified on Windows with 11 shared skills (37 builtin + 11 local = 48 enabled); a junction under the assumed home directory did not produce discovery. The actual Hermes configuration home may differ from USERPROFILE. Restart the session and follow the bootstrap instructions. Never use Hermes skill-management tools to edit the deployed directory: contribute through a separate worktree or repository connector and PR. Sync continues to publish the same physical files; no separate Hermes sync task is needed. Actual skill invocation and the installer/test scripts still require on-device validation.

## Production library expansion
The catalog evolves; discover the current skill count instead of assuming a fixed number. No new connector, plugin installation or separate upstream checkout is required. Existing sync publishes all ordinary files under skills, including references. Native engine skills remain installed in Unreal and are discovered separately. See [migration plan](docs/migration-plan.md), [compatibility](docs/compatibility.md), [upstream sources](docs/upstream-sources.md) and [behavioral evaluations](evals/README.md). After an authorized merge confirm each deployment fingerprint and fresh-client discovery before assuming rollout. No behavioral test is implied by successful publication.
