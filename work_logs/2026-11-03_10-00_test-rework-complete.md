# Task: test rework complete (11 tasks + final fix wave)

## User Prompt

> Gherkin scenarios are for me to do. I am doing the manual testing. try subagent now. if you need to add something after this message, then do and start working. go

## Plan Reference

- `docs/superpowers/plans/2026-11-02-test-rework.md`
- `docs/superpowers/specs/2026-11-02-test-requirements.md` (R1–R28)
- Design: `docs/superpowers/specs/2026-10-30-hypergraph-workbench-design.md` §10–§13

## Actions Taken

1. Executed the 11-task plan with subagent-driven development: fresh implementer per task, a task review after each, one fix round where needed.
2. Task 1 — wrote the R1–R28 requirements index; every later test names its `R#`.
3. Task 2 — fresh-venv harness: editable install, DearPyGUI pin, `test-unit` / `test-acceptance` targets with a conditional exit-5 rule.
4. Task 3 — repaired the fixture (valid UUID canvas ids, working symlink) and added `tests/test_fixture.py`.
5. Task 4 — split the suite into `tests/unit/` (strong isolation) and `tests/acceptance/` (weak, ordered); deleted four tautological placeholder tests.
6. Task 5 — acceptance tier on one session copy of the fixture (node set, hidden file, stable ids, box origin).
7. Task 6 — `editor/actions.py` behaviour layer; deleted `editor/grouping.py`.
8. Task 7 — `apply_default_layout` for fresh canvases, wired into the no-sidecar branch of `store.load`.
9. Task 8 — `python -m editor` entry point with CLI > env > `.env` > cwd resolution.
10. Task 9 — ordered editor-session acceptance scenarios on the shared fixture copy.
11. Task 10 — real M3 semantics: `apply(document, op)` with clock/actor stamps and tombstones; `merge(a, b)` by `(clock, actor)` with tombstone union and deduped lists.
12. Task 11 — testing discipline in `AGENTS.md`; the human's `MANUAL_TESTS.md` with all 11 Gherkin scenarios.
13. Whole-branch review (one reviewer, full diff) → "with fixes"; one fix wave in four commits:
    - deferred the `remove` op instead of letting `merge` undo it;
    - saved child canvases reached through an open box;
    - seeded fixture positions and wired the window gestures to `editor/actions.py`;
    - corrected test paths, the acceptance conftest comment, and the manual note.
14. Scoped re-review of the fix wave → all findings addressed, no new Critical/Important breakage.

## Errors & Solutions

| Error | Solution |
|-------|----------|
| Fixture sidecars held non-UUID canvas ids, so `Canvas.load` raised `ValueError` | Replaced with fixed UUIDs and added a regression test |
| `test-acceptance` tolerated "no tests collected" unconditionally, hiding an empty tier | Tolerate exit 5 only while no test uses the marker |
| R24 acceptance test could pass on a no-op | Strengthened to prove open → save → reload and close → save → reload |
| `merge` resurrected removed members | `remove` now raises `NotImplementedError` until observed-remove lands |
| `save_canvas` dropped edits made inside an opened folder box | Save every loaded child canvas, and load children through `store.load` |
| Manual scenario 1 expected unique positions but the fixture pinned everything at (0,0) | Seeded the fixture sidecar with the default grid |
| `dpg.popup(item, mousebutton=…)` is rejected on containers in DearPyGUI 2.3.1 | Popup window opened by a global right-click handler |

## Verification

- `./tasks.sh test-unit` — 62 passed
- `./tasks.sh test-acceptance` — 10 passed
- `./tasks.sh test` — 72 passed
- `pytest ... -k test_2_drag_persisted` alone — fails as designed (`490.0 != 610.0`), proving the weak tier
- `xvfb-run -a timeout 5 .venv/bin/python -m editor <fixture>` — exit 124, no traceback
- `.venv/bin/python -m editor --help` — exit 0, no DearPyGUI context

## Files Touched

- `docs/superpowers/specs/2026-11-02-test-requirements.md` — R1–R28 index
- `hypergraph-easy-library/pyproject.toml`, `tasks.sh` — markers and tier targets
- `hypergraph-easy-library/tests/conftest.py`, `tests/test_fixture.py`, `tests/unit/*`, `tests/acceptance/*` — the two tiers
- `hypergraph-easy-library/tests/fixture_folder/.canvas/canvas.json` — UUID id and seeded positions
- `hypergraph-easy-library/src/hypergraph_easy/canvas.py`, `store.py`, `merge.py` — layout, child loading, M3 semantics
- `editor/actions.py`, `editor/entry.py`, `editor/__main__.py`, `editor/window.py` — behaviour layer, entry point, GUI wiring
- `editor/grouping.py` — deleted
- `AGENTS.md`, `MANUAL_TESTS.md` — testing discipline and the human's checklist
- `PROJECT_STATE.md`, `NEXT_STEPS.md` — state sync

## Next Steps

- Manual pass of `MANUAL_TESTS.md` with a real window.
- M3 proper: route every canvas write through `apply(op)`, merge on load, implement observed-remove, then re-enable `remove`.
- Residuals: editable note text, group boxes visibly opening, a committed headless GUI smoke test, grouping from inside an opened child box.
