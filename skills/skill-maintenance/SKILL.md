---
name: skill-maintenance
description: "Capture reproducible Unreal MCP workflow improvements and contribute portable skill updates safely through Git."
---

# Maintain shared skills
For this library, the canonical upstream is casenave/unreal-agent-skills. Resolve the authorized maintenance repository and deployment branch before editing; downstream users may maintain their own forks. At significant workflow completion, verified correction or broken instruction, capture reusable lessons only.
- Fetch current canonical skill and references; record version/schema, reproducible conditions, tested procedure, evidence and limitations. Label untested proposals; preserve previous safeguards, layout-aware input and licensing.
- Make the smallest portable edit. Keep essential rules in SKILL.md and detailed procedures in references; no secrets, personal paths, private logs or harness-specific instructions in core. Read upstream provenance and compatibility docs before adapting; do not copy unlicensed material.
- Never edit deployed skills or switch the synced checkout. Use a separate worktree/clone or repository connector, unique branch and PR. Read detailed contribution protocol before publishing. No force push, blind conflict resolution, unauthorized merge or CI configuration change.
- Validate frontmatter, names, links, portability, retained evidence and relevant evals. Run Validate-Skills.ps1 or equivalent; disclose unrun tests. No mutation evals on shared live projects without permission.
- After authorized merge verify sync revision and fresh discovery; report evidence and gaps. For long runs read [bounded checkpoints](references/long-run-checkpoints.md).

## Required on-demand procedures
Read [detailed workflow and retained evidence](references/detailed-workflow.md) for the applicable operation before acting. Load only relevant sections when supported.
- [long-run-checkpoints.md](references/long-run-checkpoints.md)

For reusable lessons follow skill-maintenance.
