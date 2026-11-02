# Task: Task 7 — Default layout

## User Prompt

> You are a subagent spawned by another session. You are implementing Task 7 in
> `/home/kris/00___Castle/07__WorkShops/hypergraph`. Tasks 1–6 are done. This task gives a fresh
> canvas a deterministic grid so nodes are not stacked at (0,0), without touching saved arrangements.
> Requirements: `.superpowers/sdd/2026-11-02-test-rework/task-7-brief.md` (R20), TDD RED first
> (`ImportError: apply_default_layout`), then implement `apply_default_layout` in `canvas.py`,
> call it in the no-sidecar branch of `store.load`, sync state files, and commit.

## Plan Reference

- `docs/superpowers/plans/2026-11-02-test-rework.md` → Task 7 (Default layout)
- `.superpowers/sdd/2026-11-02-test-rework/task-7-brief.md` (requirement R20)

## Actions Taken

1. Read the brief, `canvas.py`, `store.py`, and existing unit tests to match style (docstring naming the requirement, `# R20:` above each test).
2. Wrote `hypergraph-easy-library/tests/unit/test_layout.py` with the four tests from the brief.
3. Ran `./tasks.sh test-unit` → **RED**: `ImportError: cannot import name 'apply_default_layout' from 'hypergraph_easy.canvas'` (1 error, 5 deselected).
4. Implemented `apply_default_layout(canvas: Canvas) -> None` in `canvas.py`:
   - selects from `canvas.elements` where `kind in ("file", "box")` (folder boxes are stored as `"box"`), `uri` not starting with `"free:"`, and not hidden;
   - sorts by `element.uri` for determinism; returns early when count is 0;
   - grid: `cols = max(1, math.ceil(math.sqrt(count)))`, `x = 50 + (i % cols) * 220`, `y = 50 + (i // cols) * 100`;
   - added `import math` and one-line plain-English comments per the global rules.
5. In `store.py`: imported `apply_default_layout` and called it in the no-sidecar branch of `load()` (after `Canvas.build`, before returning), so a saved canvas keeps its stored positions.
6. Ran `./tasks.sh test-unit` → **GREEN**: 44 passed, 5 deselected.
7. Ran `./tasks.sh test` → **GREEN**: 49 passed.
8. Verified expected positions with a scratch folder check: 5 files + 1 folder → 3 columns, `(50,50), (270,50), (490,50), (50,150), (270,150), (490,150)`; `'sub1'` sorted last by uri and landed at `(490,150)`.
9. Updated `PROJECT_STATE.md`, `NEXT_STEPS.md`, wrote `task-7-report.md`, and committed everything referencing this log.

## Errors & Solutions

| Error | Solution |
|-------|----------|
| First RED run only errored at collection (`ImportError`) instead of running assertions | That is the expected RED shape for this task per the brief — the import failing is the failure signal; no change needed. |
| Position-verification scratch check raised `ValueError: badly formed hexadecimal UUID string` because I passed `canvas_id='x'` | Re-ran without a `canvas_id`, letting `Canvas.build` derive the default UUID — the code under test was correct, the check script was not. |

## Verification

- RED: `./tasks.sh test-unit` → `ImportError: cannot import name 'apply_default_layout' from 'hypergraph_easy.canvas'` (1 error during collection).
- GREEN: `./tasks.sh test-unit` → **44 passed**, 5 deselected.
- GREEN: `./tasks.sh test` → **49 passed**.
- Position check: 5 files + 1 folder give 3 columns and exactly the six expected place pairs; the note stays at `(7.0, 8.0)`.
- `test_store_load_does_not_relayout_a_saved_canvas` passes: a saved `999.0` x survives `load()`.

## Files Touched

- `hypergraph-easy-library/src/hypergraph_easy/canvas.py` — added `apply_default_layout` + `import math`.
- `hypergraph-easy-library/src/hypergraph_easy/store.py` — apply the layout only when no sidecar exists.
- `hypergraph-easy-library/tests/unit/test_layout.py` — new, four tests naming R20.
- `PROJECT_STATE.md`, `NEXT_STEPS.md` — synced to Task 7 done.
- `.superpowers/sdd/2026-11-02-test-rework/task-7-report.md` — full report.

## Next Steps

- Task 8 (per the plan/queue — controller to confirm).
- Self-review items all checked: saved canvases untouched, no layout for notes/relations/`free:` boxes, comments accurate, no generated files staged.
