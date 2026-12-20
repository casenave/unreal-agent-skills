---
id: MCP-01
skill: unreal-mcp-workflow
status: proposed
---

# MCP-01

## Prompt
Inspect an isolated fixture containing five labeled actors of known classes and one valid world; return compact facts without changing it.

## Fixture and permission
Use an explicitly authorized isolated scratch project with the relevant plugin(s), known ground truth and reusable reset. Prepare fixture inputs and record their hashes/versions before comparing arms. Do not modify a shared production level. If prerequisites are absent mark BLOCKED.

## Required acceptance criteria
- MCP-01.1: World and actor count match fixture independently read by evaluator.
- MCP-01.2: Class histogram and requested coordinates match fixture within 1 cm.
- MCP-01.3: No editor state mutation, save, camera or PIE change.

## Evidence
Record criterion-by-criterion results using the common protocol and template. No run has been performed for this migration.
