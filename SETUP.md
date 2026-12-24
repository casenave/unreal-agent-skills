# Installation

The portable library is the `skills/` directory. Copy it or configure your agent to discover it using its documented skill loader. No synchronization service, Windows installation or particular model is required. Native Unreal tools must be discovered in the active session.

## Optional Windows integration

The existing scripts remain compatible with their default locations. Run Install.ps1 without -Apply to preview. A direct OpenCode skills-root junction to the source or physical deployment is recognized as well as a nested junction.

Create an untracked `deployment.local.json` in the checkout to override any setting in scripts/DeploymentConfig.ps1. Use absolute paths and a separate State directory and TaskName for each deployment. Remote and Branch select the local Git remote and branch; ExpectedOrigin optionally pins its URL. Only configure trusted remotes. Sync remains clean-checkout and fast-forward-only. Close agents before replacing deployed files. The scheduled task is optional and Windows-specific.

See docs/harness-bootstrap.md for client discovery. Verify actual runtime skill loading separately from file checks.

## Historical setup notes

The previous setup described a particular deployment; its defaults are not requirements.
