# Windows setup
Clone to C:\Repos\unreal-agent-skills on each PC. Close agents and Unreal before switching paths. Review existing skills against the canonical files first, including any extra skills. The installer previews by default; -Apply creates junctions and preserves old directories as timestamped sibling backups. Existing unrelated junctions are rejected. No asset cache or scripts are moved.

PC running Unreal only:
```powershell
.\scripts\Install.ps1 -Targets Unreal
.\scripts\Install.ps1 -Targets Unreal -Apply
.\scripts\Test.ps1 -Targets Unreal
```
Main PC: use -Targets Unreal,OpenCode,Pi if all three are needed. Restart harnesses and verify native skill discovery separately. Run scripts/Sync.ps1 to fast-forward a clean clone. Local edits affect the canonical Git working tree immediately; commit via a branch and PR. Backups must be reconciled before deletion. Unreal's Agent Plugin Toolset must point to the UnrealAssetLibrary root. The initial nine skills were reconstructed from MCP descriptions and instruction bodies; original file bytes and auxiliary resources were not verified. Some instructions refer to local scripts or ChatGPT project documentation not included here.
