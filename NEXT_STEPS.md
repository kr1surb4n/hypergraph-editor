# NEXT_STEPS.md — Active Queue

Only the immediate work. Completed items move to `PROJECT_STATE.md`.

## Now
- `m2-canvas` is frozen at `46c9108` for the user's manual Gherkin pass on their copy.
- P0 blockers I0-I3 (Add Box alias mapping, double-click open/close via global handler, visible toolbar, editable note text) are fixed on `m2-editor-polish` and pushed to sync hub.
- I7 (note input width bounded at 180, box default width 200 for manual corner-drag resize) fixed on `m2-editor-polish` and pushed.
- Resizable nodes implemented: `add_item_resize_handler` persists w/h to model, auto-saves.
- **Container feature complete** (Tasks 1-4): open boxes act as visual containers with bounded, draggable children.
  - Model: `Canvas.containers` tracking, relative coords on open/close, `_walk()` yields children at relative (0,0) offset
  - View: drag open box moves children together; child drag clamped to box bounds; resize clamps children
- **Headless GUI smoke test committed** (editor/tests/test_editor_smoke.py)
- Next: user runs `MANUAL_TESTS.md` on `m2-canvas` copy after `./tasks.sh sync-down`, fills `TEST_REPORT.md`, reports results.

## Next
- Merge `m2-editor-polish` back to `main` once the fixes are green and user verifies.
- Wire every canvas mutation through `apply(op)` and merge on load (M3 proper); implement observed-remove for membership at the same time, then re-enable the `remove` op.
- Small residuals from the final re-review: grouping selected nodes from inside an opened child box.

## Blocked / waiting
- Nothing.
