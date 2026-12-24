# Windows setup
Clone to C:\Repos\unreal-agent-skills on each PC. Close agents and Unreal before switching paths. Review existing skills against the canonical files first, including any extra skills. The installer previews by default; -Apply publishes ordinary files for Unreal and preserves previous installations. Local harness junctions may remain. Existing unrelated junctions are rejected. No asset cache or scripts are moved.

PC running Unreal only:
```powershell
.\scripts\Install.ps1 -Targets Unreal
.\scripts\Install.ps1 -Targets Unreal -Apply
.\scripts\Test.ps1 -Targets Unreal
```
Main PC: use -Targets Unreal,OpenCode,Pi if all three are needed. Restart harnesses and verify native skill discovery separately. Run scripts/Sync.ps1 to fast-forward a clean clone. Local edits through junctions affect the live Git working tree immediately; do not edit there. Use a separate worktree/clone or repository connector for contributions. Backups must be reconciled before deletion. Unreal's Agent Plugin Toolset must point to the UnrealAssetLibrary root. The original nine skills were reconstructed from MCP descriptions and instruction bodies; original file bytes and auxiliary resources were not verified. The shared skills now use capability-based instructions and optional client-specific references. Existing asset-library scripts remain on the Unreal host; they are not installed by this repository. Read skill-maintenance before contributing: deploy from main only, and use a separate worktree/clone or repository connector for topic branches and PRs.


## Using the shared skills

Local clients read the skill directories through their existing discovery paths. A remote MCP client can discover and read SKILL.md with AgentPluginToolset.ListCapabilities/GetCapabilities; auxiliary references may need a separate authorized file read or GitHub fetch. On the main PC, existing OpenCode/Pi junctions can point to UnrealAssetLibrary/skills, which must be a real directory; only install/test the Unreal physical deployment in that setup. Refresh discovery after synchronization and test the actual image/vision capabilities of the chosen model.

## Validation

GitHub Actions runs structural checks on pull requests and pushes to main. Run `./scripts/Validate-Skills.ps1` and `python scripts/validate_catalog.py` locally before contributing. These checks do not exercise Unreal or validate skill behavior.

## Automatic sync (each Windows computer)

Run in the existing deployment checkout on main, as the same Windows account that uses Git and Unreal. First ensure interactive Git authentication works and the working tree is clean.

```powershell
git pull --ff-only
.\scripts\Sync.ps1
.\scripts\Install-SyncTask.ps1
.\scripts\Install-SyncTask.ps1 -Apply
```

The installer previews first, then registers UnrealAgentSkills-Sync with a five-minute repetition plus logon and requests an initial run. It runs only in the logged-in user session (including a disconnected session if still logged in), with limited privileges; no password is stored by this installer. Existing Git credentials must already work. The task avoids interactive Git prompts, refuses non-main/dirty/ahead/diverged checkouts and syncs canonical origin/main only. No reset, stash or push is performed. It has a four-minute execution limit and ignores overlapping runs. A local exclusive lock also protects against simultaneous manual sync. Status: `%LOCALAPPDATA%\UnrealAgentSkills\sync-status.txt` (one line overwritten each completed run). Event log: `sync.log` in the same directory (only updates, new/changed errors, and recovery; consecutive identical errors are not appended; rotates at 1 MiB, retaining one previous file). Existing log history is preserved. A stopped PC or logged-out user will not sync until the task can run again. Skill caches may need a new session.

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

## Required migration: physical Unreal skill directory

Unreal AgentPluginToolset rejects the previously installed external NTFS junction (observed ListCapabilities warning). Use real files within UnrealAssetLibrary, not a link. On both PCs, in the clean main checkout, run `.\scripts\Publish-Skills.ps1 -Install` (preview), then `.\scripts\Publish-Skills.ps1 -Install -Apply` and `.\scripts\Publish-Skills.ps1 -CheckOnly`. Close Unreal and local harnesses during migration to avoid file locks. First deployment preserves the original directory/junction at the printed backup location; Git remains canonical. Later sync calls stage and hash-check the whole tree, update the managed physical directory only if its current fingerprint matches the recorded manifest, and refuse local edits. No asset cache is copied from the repository. OpenCode and Pi can keep their existing links to the real Unreal directory. Reload sessions and verify MCP discovery after migration. Windows directory swap and actual MCP discovery must be tested on-device.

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
The shared catalog now proposes 20 skills (11 retained and enriched, 9 new). No new connector, plugin installation or separate upstream checkout is required. Existing sync publishes all ordinary files under skills, including references. Native engine skills remain installed in Unreal and are discovered separately. See [migration plan](docs/migration-plan.md), [compatibility](docs/compatibility.md), [upstream sources](docs/upstream-sources.md) and [behavioral evaluations](evals/README.md). After an authorized merge confirm PC1/PC2 fingerprints and fresh-client discovery before assuming rollout. No behavioral test is implied by successful publication.

## OpenCode direct skills-root junction

Both the legacy `.config/opencode/skills/unreal` junction and a direct `.config/opencode/skills` junction to `%LOCALAPPDATA%/UnrealAssetLibrary/skills` are supported. Install and Test preserve the direct junction and verify the physical deployment; they never create a nested junction inside it. Unexpected root links are rejected. After synchronization restart OpenCode and verify actual skill discovery.
