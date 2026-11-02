# Task: Task 9 — Acceptance tier for the editor session (weak isolation)

## User Prompt
> Subagent prompt: implement Task 9 of the test rework — write the five ordered
> editor-session scenarios in
> `hypergraph-easy-library/tests/acceptance/test_editor_session.py` on the
> shared `live_folder` fixture copy, prove the weak isolation on purpose with a
> single-test run, log and commit.

## Plan Reference
- `.superpowers/sdd/2026-11-02-test-rework/task-9-brief.md` (Steps 1–3)
- Requirements: R21 (drag + save/reload), R22 (box members persist), R23 (note persists), R24 (open/close persists)

## Actions Taken
1. Read the brief, `tests/acceptance/conftest.py`, `editor/actions.py`, `canvas.py` and the existing acceptance test for style. — read only
2. Wrote the five ordered tests (`test_1_drag_and_save` … `test_5_open_close_persists`) in exact definition order, using `load(live_folder)` + `editor.actions`, module docstring stating the ordering contract. — `hypergraph-easy-library/tests/acceptance/test_editor_session.py`
3. First honest run of the tier (the RED step): **10 passed** — the RED state is unobservable at tier level because the tier itself is the ordering guarantee; a solo run is the honest RED (see probe below).
4. Isolation probe on purpose: ran only `test_2_drag_persisted` → **1 failed** with `AssertionError: assert 0.0 == 120.0` (fresh session copy starts at `0.0`; scenario 1's save is missing). — command in Verification
5. Re-ran the whole tier green, then unit and full suite. — commands in Verification

## Errors & Solutions
| Error | Solution |
|-------|----------|
| None blocking. Note: `test_2_drag_persisted` fails with `assert 0.0 == 120.0` (pytest phrasing), not literally `0.0 != 120.0` | Recorded the exact pytest output in the report; it is the same comparison the brief predicted |

## Verification
- `./tasks.sh test-acceptance` → `10 passed, 48 deselected in 0.03s` ✔
- `./tasks.sh test-unit` → `48 passed, 10 deselected in 0.04s` ✔
- `./tasks.sh test` → `58 passed in 0.05s` ✔
- Isolation probe: `./.venv/bin/pytest hypergraph-easy-library/tests -q -m acceptance -k test_2_drag_persisted` → `1 failed, 57 deselected` — `AssertionError: assert 0.0 == 120.0` at `test_editor_session.py:39` ✔
- Probe re-run follow-up: whole tier green again after the probe ✔
- `git status --short`, filtered under `tests/fixture_folder/`: 0 lines → committed fixture untouched (writes go only through the `tmp_path` session copy) ✔

## Files Touched
- `hypergraph-easy-library/tests/acceptance/test_editor_session.py` — new: five ordered scenarios (R21 ×2, R22, R23, R24)
- `work_logs/2026-11-02_21-20_task-9-editor-acceptance.md` — this log
- `PROJECT_STATE.md`, `NEXT_STEPS.md` — Task 9 marked done, counts updated
- `.superpowers/sdd/2026-11-02-test-rework/task-9-report.md` — subagent report

## Next Steps
- Task 10 of the test rework (per the plan's task order).

## Fix: prove both open and close persist (review Important finding)

1. Review approved the tier but `test_5_open_close_persists` could not fail — `sub_a` starts closed and the sidecar stores it closed, so a no-op round trip passed.
2. Applied the controller ruling: open → save → reload assert `"open"`, then close → save → reload assert `"closed"`; comments kept accurate, docstring reworded (only canvas-changing scenarios save; solo `test_2` sees `0.0` inline fact). — `hypergraph-easy-library/tests/acceptance/test_editor_session.py`
3. Re-ran: `./tasks.sh test-acceptance` → `10 passed, 48 deselected in 0.03s`; `./tasks.sh test` → `58 passed in 0.05s`; solo probe `-k test_2_drag_persisted` → `1 failed` (`assert 0.0 == 120.0`), still failing as designed.
4. Fix report appended to `.superpowers/sdd/2026-11-02-test-rework/task-9-report.md`.
