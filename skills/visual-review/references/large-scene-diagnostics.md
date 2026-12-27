# Large generated scenes: clean captures and diagnostics

## Large generated scenes: clean captures and diagnostics

- Hide generated-scene helpers (PCG volumes, bounds volumes, brush actors) with `set_is_temporarily_hidden_in_editor(True)` before editor captures and restore them afterwards; otherwise wireframes dominate aerials. Temporarily un-hide the single actor whose generated components you need to show (for example a Shape Grammar facade attached to its PCG volume).
- For a 300+ m district, choose capture poses from the actual building manifest (centroid, street axis) instead of fixed offsets; an aerial that is too close or a street shot aimed at an old coordinate is not comparable evidence.
- A uniform wash on horizontal ground planes seen from a high camera, while walls and props are exposed correctly, indicates grazing sky reflection on a rough material, not missing textures; confirm with a street-level capture and by temporarily swapping the material before changing light intensities.
- Keep a before/after capture pair for each geometric fix at the same pose (for example: walls squeezed to 20 cm by a wrong z-scale -> full-height walls; facade modules offset by the actor origin -> aligned facade; streaked ground plane -> tiled cobbles). Name files by defect and stage so the report can cite them.
- If a narrow watercourse or trench is legible nearby but disappears from an aerial, compare the **same high camera** before/after a temporary terrain LOD diagnostic, as well as a matching near view. Do not mistake camera-dependent terrain occlusion for absent Water Bodies. Restore test overrides; validate actual pixels after save/reload. See [Landscape / Water diagnostics](../../pcg-world-generation/references/landscape-water-integration.md).

