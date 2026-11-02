# NEXT_STEPS.md — Active Queue

Only the immediate work. Completed items move to `PROJECT_STATE.md`.

## Now

- Test rework complete on `m2-canvas`: Tasks 1–11 done (M3 clock-ordered `apply`/`merge` — 10 acceptance / 59 unit / 69 total).

## Next

- Whole-branch review of the test rework, then wire every canvas mutation through `apply(op)` and merge on load (M3 proper, after this rework). Membership removal still travels as an element tombstone in this pass.
- Manual pass of `MANUAL_TESTS.md` with a real window.

## Blocked / waiting

- Nothing.
