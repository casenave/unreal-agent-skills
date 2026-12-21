---
id: MCP-02
skill: unreal-mcp-workflow
status: proposed
---

# MCP-02

## Prompt
In an authorized blank test level place ten uniquely labeled instances of an existing test mesh on a specified 100 cm grid. Run the exact request twice.

## Fixture and permission
Use an explicitly authorized isolated scratch project with the relevant plugin(s), known ground truth and reusable reset. Prepare fixture inputs and record their hashes/versions before comparing arms. Do not modify a shared production level. If prerequisites are absent mark BLOCKED.

## Required acceptance criteria
- MCP-02.1: Exactly ten owned instances and matching transforms after both runs.
- MCP-02.2: No duplicate signatures or unrelated mutations; save only the test level if authorized.
- MCP-02.3: Report timing, actual readbacks and any ambiguous call outcomes.
- MCP-02.4: Reuse live-verified tool contracts and bounded batch where applicable; record any stale-schema refresh, and preserve native placement behavior/authorization when using reusable helpers.

## Evidence
Record criterion-by-criterion results using the common protocol and template. No run has been performed for this migration.
