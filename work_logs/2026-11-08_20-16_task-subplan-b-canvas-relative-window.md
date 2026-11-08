# Work Log — 2026-11-08 — Sub-plan B: container window canvas-relative position

## Task
Sub-plan B of `2026-11-08-entity-representations.md`: the floating container window must be positioned canvas-relative (follow the canvas scroll) and write back canvas-relative coordinates on drag end.

## TDD
- Plan written: `docs/superpowers/plans/2026-11-08-subplan-b-canvas-relative-window.md` (writing-plans; self-reviewed; awaiting execution-method confirmation — executed inline per the user's "go with sub-plan B").
- Task 1 (RED→GREEN): `_get_canvas_scroll()` reads scroll of the hosting window (`_host_window` climbs from the tab editor to its window; DPG rejects scroll on node editors — "Incompatible type" [1002]). Tests: default zero / reads editor scroll.
- Task 2 (RED→GREEN): `_open_container` positions container window at `box.presentation + scroll` (create + refresh branches). Test: window lands at canvas-relative pos + scroll.
- Task 3 (RED→GREEN): `_sync_container_position` writes screen − scroll back as canvas-relative; equality check in canvas space. Test: drag end writes canvas-relative back.
- Full suite during task work: 140 passed (136 prior + 4 new).

## Issues found (via TDD RED tests)
- DPG 2.3.1 scroll queries (`get_x_scroll`/`get_y_scroll`) reject node editor items — the scroll owner must be the hosting window. Fixed by climbing with `_host_window`.

## Verification
- `./tasks.sh test` → **140 passed**.

## State
- Design sub-plan B marked completed; sub-plans C–F remain pending; next is sub-plan C (entity owns canvas coordinates).

## Next
- Sub-plan C: move canvas coordinates into the entity model as canonical state.
