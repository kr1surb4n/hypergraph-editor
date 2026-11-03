# NEXT_STEPS.md — Active Queue

Only the immediate work. Completed items move to `PROJECT_STATE.md`.

## Now
- `m2-canvas` is frozen at `46c9108` for the user's manual Gherkin pass on their copy.
- P0 blockers I0-I3 (Add Box alias mapping, double-click open/close via global handler, visible toolbar, editable note text) are fixed on `m2-editor-polish` and pushed to sync hub.
- I7 (note input width bounded at 180, box default width 200 for manual corner-drag resize) fixed on `m2-editor-polish` and pushed.
- Resizable nodes implemented: `add_item_resize_handler` persists w/h to model, auto-saves.
- Open boxes appear as containers (▼ theme, label shows dimensions) but children not yet bounded/constrained.
- Next: user runs `MANUAL_TESTS.md` on `m2-canvas` copy after `./tasks.sh sync-down`, fills `TEST_REPORT.md`, reports results.
- **Container feature** — Plan created in `CONTAINER_FEATURE_PLAN.md`: Phase 1 model (container tracking, relative coords), Phase 2 view (relative positioning, box drag moves children), Phase 3 constraints (clamp children to box bounds), Phase 4 resize→bounds.

## Next
- Merge `m2-editor-polish` back to `main` once the fixes are green and user verifies.
- Wire every canvas mutation through `apply(op)` and merge on load (M3 proper); implement observed-remove for membership at the same time, then re-enable the `remove` op.
- Small residuals from the final re-review: a committed headless GUI smoke test, grouping selected nodes from inside an opened child box.
- Implement container feature Phase 1–4 per `CONTAINER_FEATURE_PLAN.md`.

## Blocked / waiting
- Nothing.
