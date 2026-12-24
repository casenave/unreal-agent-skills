---
id: PCG-TOOLKIT-01
skill: pcg-validation-optimization
status: proposed
---
# Reusable validation toolbox on a procedural crossing

Authorized disposable scratch fixture: two adjoining ground sections, a bridge, a known ghost-collider negative case, native PCG vegetation and at least three mutually distinct seeds with original override state recorded. Include intentional building/road AABB overlap and missing support. Establish ground truth before running.

## Required acceptance criteria

- Discover live API/schema and load the repository helper at the candidate revision; use compact bounded callbacks without arbitrary per-instance changes.
- Detect wrong-height/wrong-owner collision and absent support; after source correction, geometry/physical samples match tolerance and intended seam triplets pass. Negative fixtures must actually fail.
- Report actual world AABBs and conservative overlaps, preserve deliberate contacts, validate real transforms and support, and distinguish broad/narrow phase.
- Serial generation of at least three seeds, same-seed idempotence, actual geometry/diagnostics and invariant readback. Inject one generation/check failure; original overrides and generated baseline restored and checked. No temporary seed saved.
- Owned PIE: verified spawn, actual capsule sweeps and per-tick out-and-back crossing; negative blocked route fails instead of teleporting, and actual configured keyboard mapping validated separately.
- Refuse a save with unrelated dirty packages, active PIE or failed reports; then save only validated named packages and verify persistence on reopen.
- Record actual screenshots, runtime measurements, versions, test counts, failures, tool calls and untested properties. Never modify a shared live project for the eval.

Offline Python unit checks are not this live fixture evaluation. The BVH/trace, seam and support checks have limited read-only smoke tests in the current UE 5.9 editor; other packaged callbacks need live eval.
