# Production art direction

## Production art direction
Read game-production for the playable milestone and ui-authoring, audio-authoring and niagara-authoring only where relevant. Establish a focal point, visual hierarchy, traversal readability, dominant material palette, lighting contrast, player-scale silhouettes and feedback timing. Test one coherent art change against the same camera and route; check the real scene in motion, not only composition in a still. A higher asset count is not inherently better. Measure performance separately and preserve asset-first constraints.

## Concept-driven pilot and visual convergence

For large worlds, agree on a representative small sector and a fixed set of anchor cameras before scaling artistic production. If a user wants image-to-image concept art from actual greybox views, freeze the relevant greybox camera manifest after validating spatial/gameplay structure; retain originals, camera pose/FOV/aspect and intended landmarks. Use the approved concept images as creative targets, not proof of implementation. Do not require the user to finalize concept art before the greybox views exist in that workflow.

At each pass:
1. Compare actual greybox/current render and concept at the same anchor view; record the largest gaps in foreground, midground and background. Prioritize masses, skyline, depth, dominant architectural/vegetation silhouettes, scale and focal point before microdetail.
2. Select a coherent high-impact change (asset family, spatial composition, lighting/atmosphere, materials or density); use asset-first re-search when the available kit cannot approach the target. Native reusable PCG/lighting/material mechanisms remain the source of truth; do not mask missing composition with props or arbitrary scatter.
3. Reinspect actual pixels at the anchor and a player-height route, preserving gameplay. Keep the best checkpoint. If several passes remain visually poor despite technical success, change strategy rather than repeat technical optimization or expand the footprint.
4. Gate extrapolation on explicit visual acceptance of the representative sector (human/director review when available) plus required playability and representative hardware performance checks. Reuse the validated parameterized rules, not a frozen set of hand-placed output instances. Mark partial acceptance and unresolved areas separately; do not scale an unapproved look across the world.

T09 observed a playable native world and a pilot with verified mesh counts, culling settings and collisions, yet user review still judged the result far from concept art (sparse vegetation, generic buildings, weak depth and harsh lighting). The proposed convergence gate is derived from that failure, not a validated artistic score or a guaranteed recipe for a final look.
