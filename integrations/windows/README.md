# Optional Windows deployment adapter

The entry points remain in `scripts/` for backward compatibility with existing scheduled tasks. No part of this adapter is required to consume the portable `skills/` catalog. The optional compatibility profile keeps existing client names, defaults, and CLI-specific operations isolated from generic junction installation and validation.

The following illustrates an independent installation. Save only **locally**, as ignored `deployment.local.json` at the repository root; replace example paths with actual absolute paths.

```json
{
  "State": "D:/ExampleDeployment/state",
  "Unreal": "D:/ExampleDeployment/published/skills",
  "OpenCode": "D:/ExampleDeployment/opencode/skills/unreal",
  "Pi": "D:/ExampleDeployment/pi/skills/unreal",
  "OpenCodeInstructions": "D:/ExampleDeployment/opencode/AGENTS.md",
  "PiInstructions": "D:/ExampleDeployment/pi/AGENTS.md",
  "Remote": "origin",
  "Branch": "main",
  "TaskName": "Example-Skill-Sync"
}
```

All settings are optional; compatibility defaults are defined in `integrations/windows/LegacyDefaults.ps1`. Set `ExpectedOrigin` to an exact trusted remote URL if a pin is desired before first sync. Otherwise the first successful sync records its checkout, branch, remote name and URL fingerprint. Do not put credentials in configuration or remote URLs. Existing state and junctions are preserved; never use the same State for independent deployments. Review previews before applying. See [setup](../../SETUP.md) for publication, validation and rollback.
