# NEXT_STEPS.md — Active Queue

Only the immediate work. Completed items move to `PROJECT_STATE.md`.

## Now

- `m2-canvas` is frozen at `46c9108` for the user's manual Gherkin pass on their copy.
- Active branch `m2-editor-polish`: fix Add Box selection mapping, double-click open/close through a global handler, editable note text, a Close Box control, group boxes showing their members, a visible toolbar with hints, and keyboard shortcuts.

## Next

- User runs `MANUAL_TESTS.md` on the `m2-canvas` copy and reports results.
- Merge `m2-editor-polish` back to `main` once the fixes are green.
- Wire every canvas mutation through `apply(op)` and merge on load (M3 proper); implement observed-remove for membership at the same time, then re-enable the `remove` op.
- Small residuals from the final re-review: a committed headless GUI smoke test, grouping selected nodes from inside an opened child box.

## Blocked / waiting

- Nothing.
