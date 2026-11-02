# Task: Task 8 — GUI entry point (`python -m editor`) with testable folder resolution

## User Prompt

> You are a subagent spawned by another session. You are implementing Task 8 in
> `/home/kris/00___Castle/07__WorkShops/hypergraph`. Tasks 1–7 are done. This task makes
> `python -m editor` work and gives folder resolution a testable, display-free function.
> Read `.superpowers/sdd/2026-11-02-test-rework/task-8-brief.md` first — it is the
> requirements, with exact precedence and parsing rules.

## Plan Reference

- `.superpowers/sdd/2026-11-02-test-rework/task-8-brief.md` (Task 8, Steps 1–5)
- Requirement **R19** (folder resolution precedence: CLI → env → `.env` → cwd)

## Actions Taken

1. Read the brief, `PROJECT_STATE.md`, `NEXT_STEPS.md`, `tasks.sh`, `editor/window.py`,
   and the library's `pyproject.toml` (`pythonpath = ["src", ".."]` — this is how
   `editor.*` is importable from the tests).
2. Wrote the four tests first in `hypergraph-easy-library/tests/unit/test_entry.py`
   (R19 in every comment), then recorded RED.
3. Implemented `editor/entry.py`: `resolve_folder(cli_arg, env, cwd)` with precedence
   CLI arg → `env["PROJECT_FOLDER"]` → `PROJECT_FOLDER=` in `<cwd>/.env` → `cwd`;
   returns `Path(...)` unresolved so tests compare exactly. `.env` parsing: strip
   whitespace, skip blanks and `#` lines, split on the first `=`, strip one matching
   pair of quotes; missing key or unreadable file falls through to `cwd`.
4. Implemented `editor/__main__.py`: `--help`/`-h` prints a one-line usage and returns
   0 before any DearPyGUI import; the display path imports `dearpygui` and
   `editor.window` inside `main()`, resolves the folder, creates the context,
   calls `open_canvas(folder)`, and runs the viewport, guarded by
   `if __name__ == "__main__"`.
5. Ran the suites and `--help`, recorded GREEN, plus a quick manual edge-case check
   (single quotes, unset key, `=` inside the value).

## Errors & Solutions

| Error | Solution |
|-------|----------|
| RED (intended): `ModuleNotFoundError: No module named 'editor.entry'` | Expected failure of Step 1; fixed by implementing `editor/entry.py` |

## Verification

- RED: `./tasks.sh test-unit` → `ModuleNotFoundError: No module named 'editor.entry'`, 1 error during collection, 5 deselected.
- GREEN: `./tasks.sh test-unit` → **48 passed, 5 deselected**.
- GREEN: `./tasks.sh test` → **53 passed**.
- `.venv/bin/python -m editor --help` → `usage: python -m editor [FOLDER]  — open FOLDER (or cwd) as a canvas`, exit 0.
- Edge cases (manual): single-quote value → `/a/b`; key missing in `.env` → cwd; `PROJECT_FOLDER=a=b` → `a=b` (split on first `=`).

## Files Touched

- `hypergraph-easy-library/tests/unit/test_entry.py` — new, 4 tests naming R19
- `editor/entry.py` — new, `resolve_folder` + `_dotenv_folder`, display-free
- `editor/__main__.py` — new, `--help` before any DearPyGUI import, run path inside `main()`
- `PROJECT_STATE.md`, `NEXT_STEPS.md` — synced (Task 8 done, counts updated)

## Next Steps

- Task 9 per the test-rework plan (`NEXT_STEPS.md` queue).
- Real viewport run is out of unit scope; the display path follows `MANUAL_TESTS.md`.
