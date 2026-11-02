# Task: Write the test-rework plan (A + B + C)

## User Prompt
> The M1, M2, M3 were done but in the working editor they weren't implemented. Therefore the fixture-folder. What do you suggest? I would like you to do A and B and C. But rewrite tests so part has weak isolation and others with good isolation

## Plan Reference
- `IMPLEMENTATION_PLAN.md` (Gherkin scenarios, phases 1–8)
- `work_logs/2026-11-02_20-24_plan-assessment.md` (defects)
- `docs/superpowers/specs/2026-10-30-hypergraph-workbench-design.md` (§12, §13)

## Actions Taken
1. Mapped A/B/C onto three test layers and wrote `docs/superpowers/plans/2026-11-02-test-rework.md` (11 tasks).
2. Verified the fixture node set on a temp copy with UUID ids — exactly 9 elements, `.hidden` hidden, `.canvas` and the symlink skipped.
3. Checked the layout arithmetic (6 items → 3 columns, positions 50/270/490 × 50/150).
4. Self-reviewed the plan: task counts corrected to 34 non-acceptance tests, acceptance marker placed in Task 4, `FIXTURE` centralised in `tests/conftest.py`.

## Design Chosen
- **A** — `docs/superpowers/specs/2026-11-02-test-requirements.md` (R1–R28) is written first; every test names its id.
- **B** — the 31 working M1 unit tests are kept and moved to `tests/unit/`, not discarded.
- **C** — `tests/acceptance/` runs on one session copy of the committed fixture, ordered, mutating across scenarios: weak isolation on purpose.
- Editor behaviour lands in `editor/actions.py` so it is testable without a display.

## Errors & Solutions
| Error | Solution |
|-------|----------|
| None while planning | — |

## Verification
- Fixture simulation — 9 expected elements, hidden flag correct
- Plan self-review — coverage R1–R28, type consistency, review-focus mapping

## Files Touched
- `docs/superpowers/plans/2026-11-02-test-rework.md` — the plan
- `NEXT_STEPS.md` — queue points at the plan, blocked on approval

## Next Steps
- Human reviews the plan and picks an execution method.
- Then Task 1 (requirements index) → Task 2 (harness) → Task 3 (fixture).
