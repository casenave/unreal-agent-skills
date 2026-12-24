---
id: PCG-02
skill: pcg-world-generation
status: proposed
---

# PCG-02 — Graph-owned crossing and landscape edit

## Prompt
In the supplied procedural village, shift the stream crossing and extend the access road, keeping the banks vegetated, walkable route clear, and terrain and bridge collision correct. Keep the scene regenerable. Execute and validate the changes.

## Fixture and permission
Use an explicitly authorized isolated editor project with known working graph-owned terrain, crossing, road and vegetation layers, declared shared inputs, compatible licensed meshes, Pawn and reset procedure. Verify native PCG support for these layers before testing; mark BLOCKED if prerequisites are missing. Record graph revisions, seed, parameters, plugins and initial geometry. Do not modify a shared production level.

## Required acceptance criteria
- PCG-02.1: Identify actual ownership and edit existing graph(s) or parameters; reuse native graph spatial operations and shared inputs. No direct replacement geometry, hand-edited generated output or duplicated hardcoded placements.
- PCG-02.2: Batch related repeated graph operations in editor Python using verified native contracts; record external/internal calls separately and inspect actual outputs rather than tool success alone.
- PCG-02.3: The edited crossing and route are connected; configured clearance holds for asset bounds, vegetation remains outside exclusion corridor, and solid surfaces block Pawn while water and exclusion volumes do not. Verify ground traces, capsule clearance and crossing traversal in both directions.
- PCG-02.4: Clean owned output, regenerate twice from saved graphs and inputs, compare name-independent geometry/instance digest and check no stale or duplicate outputs; reopen and verify persistence. Record any unsupported checks, do not claim unverified success.
- PCG-02.5: Preserve unrelated assets and changes. Report graph ownership, assumptions, evidence and limitations. Save only authorized validated changes.

## Evidence
Use the common evaluation protocol and template. This is a proposed behavioral regression test, not a completed engine evaluation.
