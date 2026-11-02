# Task: Editor action layer (drag, box, note, save)

## User Prompt
> You are a subagent spawned by another session. You are implementing Task 6 in `/home/kris/00___Castle/07__WorkShops/hypergraph`. Tasks 1–5 are done: requirements index, harness, fixture, tier split, acceptance tier. This task creates the editor action layer that GUI callbacks will call, so behaviour is testable without a display.

## Plan Reference
- `.superpowers/sdd/2026-11-02-test-rework/task-6-brief.md`
- `docs/superpowers/plans/2026-11-02-test-rework.md` (Task 6: Editor action layer)
- Requirements covered: R21, R22, R23, R24

## Actions Taken
1. Read the brief and `editor/grouping.py`; grepped the repo for `grouping` — no source imports it (only docs and old work logs mention it).
2. Wrote the failing tests first (RED) in `hypergraph-easy-library/tests/unit/test_actions.py`: 6 tests, each comment naming its `R#` (R21–R24).
3. Ran `./tasks.sh test-unit` → `ModuleNotFoundError: No module named 'editor.actions'` (RED recorded).
4. Implemented `editor/actions.py` with a one-line plain-English comment above every function and logical step:
   - `drag(canvas, element_id, dx, dy)` — resolves via `canvas.owner_of`, raises `KeyError` for an unknown id, adds the delta.
   - `make_box(canvas, member_ids, name, x, y)` — body from the old `grouping.make_box`, plus the new `ValueError("a box needs at least two members")` guard.
   - `add_note`, `open_box`, `close_box` — delegate to `Canvas.add_note/open/close`.
   - `save_canvas` — delegates to `store.save`.
5. Fixed two slips caught before running: missing `Presentation` import, and the `uuid` import moved to the top of the module.
6. Deleted `editor/grouping.py` with `git rm` in the same commit.
7. Ran GREEN: `./tasks.sh test-unit` → 40 passed (34 + 6); `./tasks.sh test` → 45 passed.

## Errors & Solutions
| Error | Solution |
|-------|----------|
| `ModuleNotFoundError: No module named 'editor.actions'` | Expected RED state; resolved by implementing `editor/actions.py`. |
| `Presentation` used in `make_box` but not imported; `import uuid` slipped inside the function | Moved both imports to the top of `editor/actions.py` before running. |

## Verification
- RED: `./tasks.sh test-unit` → `ModuleNotFoundError` (collection error, exactly as the brief predicted).
- GREEN: `./tasks.sh test-unit` → `40 passed, 5 deselected in 0.03s` (34 existing + 6 new).
- GREEN: `./tasks.sh test` → `45 passed in 0.04s`.
- Deletion safety: `grep -rn grouping` over the repo showed matches only in docs, plans and work logs — no source file imports `editor.grouping`.

## Files Touched
- `editor/actions.py` — created: drag, make_box, add_note, open_box, close_box, save_canvas.
- `editor/grouping.py` — deleted with `git rm` (verification included in commit).
- `hypergraph-easy-library/tests/unit/test_actions.py` — created: 6 unit tests covering R21–R24.

## Next Steps
- Task 7 (per the plan) can wire the GUI callbacks to these action functions instead of touching elements directly.
- Consider a drag test against an element owned by a loaded sub-canvas if `owner_of`-based lookup should be exercised in the acceptance tier.
