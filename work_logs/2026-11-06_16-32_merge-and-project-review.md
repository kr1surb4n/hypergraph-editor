# Work Log: 2026-11-06 16:32 - Merge to Main and Step-by-Step Review

## Objective

Fix the known tab-close bug, merge the work into `main`, then review the project
step by step.

## Done

### 1. Known bug: tab-close state cleanup

DearPyGUI 2.3.1 closes tabs natively and has no tab-close callback. Added
`_reconcile_tabs()` (details in
`work_logs/2026-11-06_16-26_tab-close-state-cleanup.md`):

- drops state for tabs missing from the tab bar;
- closes the matching box and saves it;
- falls back to a remaining tab when the active one vanished.

Verified with a mutation: forcing `_reconcile_tabs()` to a no-op makes the new
test fail on the stale `tab-<box_id>` entry.

### 2. Merge

- `main` was a strict ancestor of `m2-editor-polish` (0 behind, 33 ahead).
- Fast-forwarded `main` to `c478ef8`; deleted the merged local branch.
- Tests on the merged tree: 83 passed.
- Headless startup on the merged tree: exit 0.

### 3. Review

Wrote `CODE_REVIEW_2026-11-06.md`. Method: read all source modules, tests, and
state/manual docs; ran headless probes for suspected defects. The review found:

- **P0:** reopening a box whose tab still exists creates a duplicate tab and
  raises `Error: [1009] No container to pop`.
- **P1:** every tab shows the root canvas, not the box's child canvas.
- **P1:** closing a box leaves its tab behind.
- **P1:** Add Box inside an open child box is offset by the outer box because
  `canvas.loaded` is keyed by `canvas_id`.
- **P1:** group boxes are not containers; members stay visible.
- **P1:** `--frames N` can be mistaken for the folder; paths are not validated.
- **P1:** the `editor/tests` smoke tests are never collected; one placeholder
  test, one tautological test, and two source-grep tests.
- **P2:** resize may not survive redraw visually; save on every resize event;
  dead tab functions; corrupt-JSON crash; `merge.apply` not wired; stale docs.

## Verification

```bash
./tasks.sh test                                  # 83 passed
PYTHONPATH=hypergraph-easy-library/src ./.venv/bin/python -m editor /tmp/opencode/hgtest --headless --frames 2
```

## Commits

- `6fa100a` fix(window): reconcile tab state when a tab is closed natively
- `20ff5c2` docs(project): record tab-close API fix and tab architecture logs
- `c478ef8` chore(canvas): sync docs and work_logs sidecars
- merge: `main` fast-forwarded to `c478ef8`

## Next

`NEXT_STEPS.md` now lists the review follow-ups. The first two are the P0
duplicate-tab fix and the tabs-vs-inline container decision.
