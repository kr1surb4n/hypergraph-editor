# Task: Assess IMPLEMENTATION_PLAN.md and prepare the test-rework

## User Prompt
> Reality is that tests for M1, M2 and M3 have to remade and again tested. There is a plan to follow for fixing this. Asses the plan and prepare work for next steps of fixing the issues

## Plan Reference
- `IMPLEMENTATION_PLAN.md` (Phases 1–8)
- `PROJECT_STATE.md`, `NEXT_STEPS.md`

## Actions Taken
1. Read all 11 test modules and the 6 library modules, `editor/`, `demo.py`, `tasks.sh`.
2. Ran `./tasks.sh test` — 39 passed.
3. Loaded the committed fixture directly — `ValueError: badly formed hexadecimal UUID string`.
4. Checked the venv — `hypergraph_easy` and `editor` are not installed; tests pass only through `pyproject.toml`'s `pythonpath = ["src", ".."]`.
5. Grepped for `apply(` / `merge(` — both are unused outside `merge.py`.

## Findings (evidence)

| # | Finding | Evidence |
|---|---------|----------|
| 1 | Fixture is unusable: sidecars use non-UUID ids (`test-canvas-id`, `sub-a-canvas-id`), and `derived_id` calls `uuid.UUID(...)` | `load(fixture)` → `ValueError: badly formed hexadecimal UUID string` |
| 2 | `test_fixture.py` from Phase 1 was never committed; only its `.pyc` remains | `ls hypergraph-easy-library/tests` has no `test_fixture.py` |
| 3 | Fixture symlink dangles (`../readme.md` is outside the fixture) | `link_to_readme.md -> ../readme.md` |
| 4 | Fixture lives at `hypergraph-easy-library/tests/fixture_folder`; the plan says `tests/fixture_folder`; root `tests/` is empty | `ls tests/` |
| 5 | `sub_unreachable` is a normal empty folder (755), identical to `sub_empty` | `stat` |
| 6 | M1 tests are not broken — 39 pass, all isolated with `tmp_path` | `./tasks.sh test` |
| 7 | M2 test 1 only asserts imports/callability; M2 test 2 asserts Python arithmetic (`x += 30`) | `test_m2_task1.py`, `test_m2_task2.py` |
| 8 | M3 test asserts `apply()` returns its own input; `merge()` test bypasses clock/actor and just tests dict merging | `test_m3_task1.py` |
| 9 | `merge.py`'s docstring promises LWW by clock, observed-remove and tombstones; the code does none of that (b always wins, lists are unioned) | `merge.py:22-71` |
| 10 | `apply()`/`merge()` are dead code: never called from canvas or store | `grep -rn "apply(\|merge(" src` |
| 11 | M3 has no phase in the plan's implementation order (Phases 1–8 stop at the manual test doc) | `IMPLEMENTATION_PLAN.md:223-263` |
| 12 | `tasks.sh venv` installs only `pytest`; a fresh venv cannot import `dearpygui` | `tasks.sh:19-23` |
| 13 | The plan's `create_note` duplicates the existing `Canvas.add_note` | `canvas.py:69` |

## Plan Assessment

Kept:
- Fixture inventory (hidden file, symlink, nested sidecars, `/sub_c/.env`) is the right shape.
- Dynamic grid (no fixed `cols=4`), notes under the cursor, toolbar, entry-point order.
- Gherkin scenarios are a good acceptance baseline.

Must change:
- Phase 1 needs redoing: UUID ids, a committed `test_fixture.py`, correct symlink, fixture copied into `tmp_path` for any mutating test.
- Phase 2 should not rewrite the 39 working tests wholesale; `tmp_path` remains the right tool for edge cases (unreadable folder, `.canvas` as a file, empty folder).
- Phase 3 must add behavioural M2 tests (drag through the editor action, group/ungroup, save/load after a real interaction) instead of arithmetic tautologies.
- Add an M3 phase, or explicitly defer M3; either way `merge.py` is a stub and must not be presented as done.
- Phase 5/6 need a headless testing strategy — DearPyGUI cannot be driven in this terminal; GUI code must be thin over library calls that tests can call directly.
- Add a harness step: install the package + DearPyGUI in `tasks.sh venv` so a fresh clone can run the suite.

## Errors & Solutions
| Error | Solution |
|-------|----------|
| Fixture load fails with `ValueError` | Not fixed yet — first item of the rework |

## Verification
- `./tasks.sh test` — 39 passed
- `load(fixture)` — fails as described (reproduced)

## Files Touched
- `work_logs/2026-11-02_20-24_plan-assessment.md` — this log
- `PROJECT_STATE.md` — phase/status corrected to reality
- `NEXT_STEPS.md` — queue replaced with the rework steps

## Next Steps
- Human picks the rework strategy (requirements-first rewrite vs repair-and-extend vs plan-as-written).
- Then write the rework plan with `writing-plans` and start with the fixture fix.
