# Quest, legacy-save migration, dynamic minimap and moving-NPC interaction (T08.12e/f, UE 5.9 observed)

Keep state ownership explicit and separate durable progress from transient actor IDs. Validate through real player input and owned PIE.

## Out-of-order, idempotent quest progression

- Treat collected relics/objectives as durable facts and derive the return/objective stage from them, not only from the previous stage. T08.12f user state had `QuestStage=0`, `RelicCount=3` and `bCompleted=false`: a handler that advanced to return stage only from stage 1 deadlocked permanently when all relics were collected out of order.
- Advance to the return stage when the completion condition is met and stage is earlier; handle `StartQuest` when objectives are already complete. Keep completion as a single guarded transition (e.g. stage 2→3) so repeated interaction does not re-enter rewards/feedback or change the save.
- Test canonical order, fresh out-of-order collection without first talking to the quest giver, repeated completion interaction (state and save hash unchanged), and reload/continue. Preserve terminal state on load.

## Legacy SaveGame migration

- Normalize legacy persisted combinations in `LoadProgress` (or the real native load hook) into the canonical stage/objective/flags. Make normalization pure and idempotent; do not rely on in-memory state surviving reload or rewrite unrelated save fields.
- Test against a byte-for-byte copy of a legacy save in an isolated fixture; never overwrite the user's save. Verify Continue normalizes to the return objective and one real interaction completes; verify canonical save → reload keeps state and an unchanged save hash when no new progress exists. If a user save is touched during testing, restore exact bytes and timestamp. Observed T08.12f migrated a legacy save (0 stage, 3 relics) to return stage and completed with one `E`, then restored the user save byte-for-byte.

## Dynamic minimap/HUD state

- Cache the tracked NPC/objective reference in the controller, pass world position and quest state to the HUD on state/position updates, and avoid per-tick polling where events suffice. Create/update the marker widget by state (name, color, legend, return hint) and keep objective text/visibility consistent.
- Verify the marker exists in the runtime widget tree, moves with the world target, changes color/state at the return stage and survives save/reload. Check static coordinate mappings too (an inverted pair was corrected in the observed project).
- After a UMG click or visibility mutation, wait at least one frame before reading widget visibility/state in editor Python; the readback can lag the request.

## Moving-NPC interaction

- Camera/spring-arm interaction traces can lag a moving NPC. Re-aim/update control rotation and re-read `FocusedActor` in a bounded loop until it matches the expected NPC, then send real `E` and assert the quest/state delta. Do not accept prompt text or aim alone as proof, and do not modify unrelated lever/door behavior.

## Evidence boundary

Record real input, state transitions, save hashes/sizes and dynamic widget readback plus actual runtime visual evidence. Audio audibility still requires an audio probe; mark it NOT TESTED if unavailable. No new framework or Python replacement for native Blueprint/SaveGame/widget mechanisms is implied.
