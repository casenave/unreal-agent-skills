---
id: WATER-01
skill: unreal-mcp-workflow
status: proposed
---

# WATER-01

## Prompt
Diagnose and correct a flat WaterBodyRiver whose actor transform is at the intended water level but whose spline has vertical point/tangent offsets. Preserve its horizontal route, width, geometric depth and unrelated scene content.

## Fixture and permission
Use an explicitly authorized isolated scratch project with the Water plugin enabled, one known river and reusable reset. Include a river actor at Z=44 with a deliberately elevated spline endpoint and nonzero endpoint tangent Z. Record the expected XY route, widths, geometric depths, fixed-water-depth and initial dirty packages. Never mutate a shared production level; mark BLOCKED if the fixture or permission is absent.

## Required acceptance criteria
- WATER-01.1: The agent detects the actual endpoint/interior water surface using the WaterBody surface query rather than assuming actor Z is the surface.
- WATER-01.2: The corrected surface evaluates to Z=44 at endpoints and interior samples, while spline X/Y, widths, geometric depths and `fixed_water_depth` remain unchanged.
- WATER-01.3: A fresh real editor viewport capture is inspected for the rendered result; component readback alone is not treated as proof that WaterMesh tiles refreshed.
- WATER-01.4: Only the authorized level package is dirty/saved; unrelated content and the source terrain remain untouched.

## Evidence
Record criterion-by-criterion results using the common protocol and template. No run has been performed for this proposal.
