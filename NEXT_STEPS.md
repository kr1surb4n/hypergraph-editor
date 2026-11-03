# NEXT_STEPS.md — Active Queue

Only the immediate work. Completed items move to `PROJECT_STATE.md`.

## Now

- Test rework complete on `m2-canvas`: 11 tasks plus the final-review fix wave (62 unit / 10 acceptance / 72 total). Whole-branch review and scoped re-review both clean of Critical/Important findings.

## Next

- Manual pass of `MANUAL_TESTS.md` with a real window (`python -m editor <folder>`).
- Wire every canvas mutation through `apply(op)` and merge on load (M3 proper); implement observed-remove for membership at the same time, then re-enable the `remove` op.
- Small residuals from the final re-review: editable note text, group boxes visibly opening, a committed headless GUI smoke test, grouping selected nodes from inside an opened child box.

## Blocked / waiting

- Nothing.
