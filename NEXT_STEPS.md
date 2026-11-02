# NEXT_STEPS.md — Active Queue

Only the immediate work. Completed items move to `PROJECT_STATE.md`.

## Now

- Pick the test-rework strategy (see `work_logs/2026-11-02_20-24_plan-assessment.md`).
- Repair the fixture: UUID canvas ids, committed `test_fixture.py`, fix the dangling symlink, copy it per test.
- Rewrite the M2 tests to assert editor behaviour, not Python arithmetic.
- Rewrite the M3 tests to the real op contract, or mark M3 deferred.
- Make `tasks.sh venv` install the package and DearPyGUI, so a fresh clone can run the suite.

## Next

- Default layout (`apply_default_layout`, dynamic grid) and a real `python -m editor` entry point.
- Notes (right-click at cursor, inline edit) and the toolbar.
- Manual test document from the plan's Gherkin scenarios.

## Blocked / waiting

- Test-rework strategy decision.
- M3 scope decision (real merge semantics now, or tests only for the current stub).
