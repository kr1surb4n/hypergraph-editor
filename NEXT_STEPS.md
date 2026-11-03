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
- **User verified tests pass on `m2-editor-polish`** — branch ready for merge to `main`
- **User manual test report received** (`TEST_REPORT.md`): 7/11 scenarios pass on `m2-canvas`; 4 fail because they need fixes from `m2-editor-polish`
  - Failing: Add note (I3), Create box (I0), Open/Close box (I1) — all fixed on `m2-editor-polish`
- Next: user runs `./tasks.sh sync-down` on `m2-canvas` copy, re-runs `MANUAL_TESTS.md`, updates `TEST_REPORT.md`

## Next
- Merge `m2-editor-polish` → `main` (user to run `./tasks.sh sync-up`)
- Wire every canvas mutation through `apply(op)` and merge on load (M3 proper); implement observed-remove for membership at the same time, then re-enable the `remove` op.
- Small residuals from the final re-review: grouping selected nodes from inside an opened child box.

## Blocked / waiting
- User sync-down and re-test on `m2-canvas`
