---
id: PCG-NATIVE-ADAPTER-01
skill: pcg-graph-composition
status: proposed
---

# PCG-NATIVE-ADAPTER-01

## Prompt
Extend an authorized isolated PCG graph with a small native-node branch using verified contracts and a bounded editor Python batch. Repeat the same manifest without duplicating nodes or edges. Preserve existing graph content and confirm actual procedural output after generation.

## Fixture and permission
Use a disposable graph and instance in an explicitly authorized scratch project, not a production graph. Record engine/registry identity, fixture graph digest, existing branch and expected output. Discover real node types, parameters and pin contracts and select a coherent branch supported by the adapter. Keep unrelated assets unchanged. No paid LLM comparison is required; run as a small deterministic helper integration or during authorized normal production work.

## Required acceptance criteria
- PCG-NATIVE-ADAPTER-01.1: Dry-run performs no writes; apply requires the reviewed plan digest, actual scope check and recovery point.
- PCG-NATIVE-ADAPTER-01.2: Native add/connect calls run in one bounded editor Python batch; resulting nodes, explicit overrides and exact edges are read back; no unexpected conversion nodes or unrelated graph changes.
- PCG-NATIVE-ADAPTER-01.3: Repeating the same manifest plans zero edits; a changed manifest with an old plan digest is blocked before mutation.
- PCG-NATIVE-ADAPTER-01.4: Confirm generated output through independent native generation/validation. Never save from the adapter. If saving is authorized, save only the isolated fixture after validation and reload to verify.
- PCG-NATIVE-ADAPTER-01.5: Record external calls, completed native calls, verified graph edits, elapsed time and compact output bytes separately. Check the actual session export for the audit marker; do not infer savings from intended behavior.

## Evidence
The live UE 5.9 read-only adapter probe passed; synthetic offline adapter tests passed. Mutation, generation and session-export marker extraction remain NOT TESTED for this task.
