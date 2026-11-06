# Work Log: 2026-11-06 14:11 - Fix Box Tab Creation

## Issue
Double-clicking a box opened it in the model but never created a tab.
Debug prints confirmed the double-click handler ran and reached `_open_box_tab`.

## Root Cause Investigation (Phase 1)
Evidence gathered from source, the installed DearPyGUI 2.3.1 API, and headless
context experiments (no viewport).

1. `_open_box_tab()` read `_STATE["canvas"]`, but that key is never set anywhere
   (state is per tab under `_STATE["tabs"][tag]["canvas"]`). It raised
   `KeyError: 'canvas'` before creating anything.
2. The function had been edited to call `dpg.add_item_to(...)`, which does not
   exist in DearPyGUI 2.3.1 (verified with `hasattr`). It never existed.
3. `dpg.tab(...)` is a `@contextmanager` whose `parent=` defaults to `0`
   ("current container"). Called from a callback, the current container is not
   the tab bar, so a tab would attach to the wrong parent.
4. Node tags were global (`node-<element.id>`), so drawing the same canvas in a
   second tab collided with the already-drawn root tab and `_redraw()` crashed
   with a DearPyGUI "No container to pop" error.
5. `_on_add_box()` passed `ids[0]` (a member element) to `_open_box_tab()` instead
   of the id returned by `make_box()`.
6. Tab switching was bound with `drop_callback=`, which only fires for
   drag-and-drop, not tab selection.
7. A broad `except Exception: continue` in the double-click handler swallowed all
   of the above, making the failure silent.

## Fix Implemented
- `_open_box_tab()` now takes the canvas from the active tab state and creates the
  tab with `dpg.tab(parent="tab_bar", tag=tab_tag, user_data=tab_tag, ...)`.
- Added `_node_tag()` and `_note_input_tag()` helpers; all node/note tags are
  namespaced by the tab's editor tag so the same element can appear in several
  tabs without collisions.
- `_on_add_box()` captures `box_id = make_box(...)`, marks the box open, then opens
  that box's tab.
- `_handle_global_double_click()` now hit-tests with a narrow try/except (only the
  not-yet-laid-out rect lookup), then acts outside it so real errors surface.
- Tab switching is wired through `dpg.tab_bar(callback=_switch_to_tab)`.
  `_switch_to_tab()` resolves the selected tab by tag, alias, or internal id and
  ignores unknown values.
- Removed all temporary debug prints.

## Verification
- `./tasks.sh test` → 80 passed.
- New regression test `test_open_box_tab_attaches_tab_and_switches` builds a
  headless DearPyGUI context (no viewport), draws the root tab, opens a box,
  asserts the tab is attached under `tab-<box_id>`, asserts nodes were drawn, and
  checks switching by alias, by internal id, and with an unknown value.
- Proved the test is not a tautology by reverting each fix (no `parent=`,
  then global node tags): the test fails with the documented DearPyGUI error and
  passes with the fix. Files were restored afterwards.

## Notes
- Pre-existing uncommitted changes in `NEXT_STEPS.md`, `PROJECT_STATE.md`,
  `docs/.canvas/canvas.json`, and `work_logs/.canvas/canvas.json` belong to the
  earlier tab-close API task and were left untouched.
- Tab state cleanup on native tab close remains a known limitation from that
  earlier task.
