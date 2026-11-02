# Task: Task 5 — Acceptance tier against the real fixture (weak isolation)

## User Prompt

> "You are a subagent spawned by another session. You are implementing Task 5 in `/home/kris/00___Castle/07__WorkShops/hypergraph`. Tasks 1–4 are done: requirements index, harness, repaired fixture, unit/acceptance folders. This task adds the deliberately weak-isolation acceptance tier that runs against a session copy of the committed fixture."

Controller resolutions applied: consume the existing session fixture `fixture_folder` from `tests/conftest.py` (not the `FIXTURE` constant), keep the tier ordered and weak-isolated, never write to the committed fixture, `fresh_canvas` reloads from the live copy every call.

## Plan Reference

- `.superpowers/sdd/2026-11-02-test-rework/task-5-brief.md` (Steps 1–4)
- Requirements R2, R4, R7, R18 named in the brief's scenario comments.

## Actions Taken

1. Read the brief and `tests/conftest.py` to confirm the `fixture_folder` session fixture exists.
2. Confirmed the current suite baseline: 35 passed (34 unit + 1 acceptance `test_m1_acceptance.py`), so adding 4 new acceptance tests yields the expected 5 / 34 / 39.
3. Created `tests/acceptance/conftest.py`:
   - `live_folder(tmp_path_factory, fixture_folder)` — session-scoped copy of the committed fixture with `shutil.copytree(..., symlinks=True)`.
   - `fresh_canvas(live_folder)` — `load(live_folder)` on every call, no carried state.
   - Module docstring states the tier is ordered and weakly isolated.
4. Created `tests/acceptance/test_open_folder.py` with the four brief scenarios, adjusted only to the `fixture_folder` resolution:
   - `test_open_fixture_shows_its_nodes` (R18), `test_hidden_file_is_present_and_hidden` (R2), `test_ids_are_stable_across_loads` (R4, uses `live_folder` directly), `test_opening_sub_a_shows_its_children` (R7).
   - `pytestmark = pytest.mark.acceptance` at module level; every test comment names its `R#`.
5. Ran the three harness targets and verified git cleanliness of the fixture.

## Errors & Solutions

| Error | Solution |
|-------|----------|
| None during implementation. One tooling slip: a placeholder file was written to a wrong path by the agent (not part of the repo). | Deleted the stray path before any commit; unaffected the repository. |

## Verification

- `./tasks.sh test-acceptance` → **5 passed, 34 deselected**
- `./tasks.sh test-unit` → **34 passed, 5 deselected**
- `./tasks.sh test` → **39 passed**
- `git status --short` after the runs → only the two new acceptance files plus pre-existing `NEXT_STEPS.md`/`PROJECT_STATE.md` edits; **no change inside `hypergraph-easy-library/tests/fixture_folder/`** — the committed fixture was never touched.

## Files Touched

- `hypergraph-easy-library/tests/acceptance/conftest.py` — created (live_folder, fresh_canvas)
- `hypergraph-easy-library/tests/acceptance/test_open_folder.py` — created (4 scenarios, R2/R4/R7/R18)
- `PROJECT_STATE.md` — acceptance tier marked done
- `NEXT_STEPS.md` — queue updated

## Next Steps

- Task 6 (editor actions) per the rework plan, executed by the controller.
