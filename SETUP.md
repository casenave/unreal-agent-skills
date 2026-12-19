# Windows setup
Clone to C:\Repos\unreal-agent-skills on each PC. Close agents and Unreal before switching paths. Review existing skills against the canonical files first, including any extra skills. The installer previews by default; -Apply creates junctions and preserves old directories as timestamped sibling backups. Existing unrelated junctions are rejected. No asset cache or scripts are moved.

PC running Unreal only:
```powershell
.\scripts\Install.ps1 -Targets Unreal
.\scripts\Install.ps1 -Targets Unreal -Apply
.\scripts\Test.ps1 -Targets Unreal
```
Main PC: use -Targets Unreal,OpenCode,Pi if all three are needed. Restart harnesses and verify native skill discovery separately. Run scripts/Sync.ps1 to fast-forward a clean clone. Local edits through junctions affect the live Git working tree immediately; do not edit there. Use a separate worktree/clone or repository connector for contributions. Backups must be reconciled before deletion. Unreal's Agent Plugin Toolset must point to the UnrealAssetLibrary root. The original nine skills were reconstructed from MCP descriptions and instruction bodies; original file bytes and auxiliary resources were not verified. The shared skills now use capability-based instructions and optional client-specific references. Existing asset-library scripts remain on the Unreal host; they are not installed by this repository. Read skill-maintenance before contributing: deploy from main only, and use a separate worktree/clone or repository connector for topic branches and PRs.


## Using the shared skills

Local clients read the skill directories through their existing discovery paths. A remote MCP client can discover and read SKILL.md with AgentPluginToolset.ListCapabilities/GetCapabilities; auxiliary references may need a separate authorized file read or GitHub fetch. On the main PC, existing OpenCode/Pi junctions can point to UnrealAssetLibrary/skills, which in turn points to the repository skills directory; only install/test the Unreal junction in that setup. Refresh discovery after synchronization and test the actual image/vision capabilities of the chosen model.

## Local validation (GitHub Actions paused)

The automatic workflow is archived at `docs/ci/validate.yml` outside `.github/workflows` to avoid consuming GitHub Actions minutes. Run `.\scripts\Validate-Skills.ps1` in a checkout before publishing skill changes; record the result or any unavailable checks in the PR. This structural check does not exercise Unreal or validate skill behavior. To resume CI, restore the archived workflow to `.github/workflows/validate.yml` only after confirming quota and repository settings.
