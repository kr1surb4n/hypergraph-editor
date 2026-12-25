# Work Log: 2026-11-06 16:26 - Tab Close State Cleanup

## Problem

DearPyGUI closes tabs natively with the tab's X button. Version 2.3.1 has no
tab-close callback (`set_tab_close_callback` does not exist), so closing a box
tab left two pieces of broken state:

- `_STATE["tabs"]["tab-<box_id>"]` stayed behind, holding a `canvas` and an
  `editor` tag that DearPyGUI had already deleted.
- The box stayed at `representation: "open"`, so double-clicking it in the root
  tab tried to close it again instead of reopening its tab.

The worst case was closing the active tab: if any handler ran before the tab bar
reported the new selection, it could look up a deleted editor.

## Root cause

The application only ever added tab state. Nothing removed it, because the GUI
framework gave no close notification to hook.

## Fix (`editor/window.py`)

- Added `_reconcile_tabs()`, which compares `_STATE["tabs"]` against the tab
  bar's actual children.
- Any tracked tab that is no longer in the tab bar was closed by the user:
  - its state entry is dropped;
  - if it was a box tab (`tab-<box_id>`), `actions.close_box()` marks the box
    closed again and the canvas is saved, so a double-click can reopen it;
  - if the active tab was removed, the active tab falls back to a remaining tab.
- `_get_active_tab_state()` and `_switch_to_tab()` both reconcile first, so
  stale state is cleaned up on the next interaction even for a non-active tab.
- Guarded with `dpg.does_item_exist("tab_bar")` so unit tests and early startup
  do not touch a missing tab bar.

## Verification

- `./tasks.sh test` -> 83 passed.
- Real startup: `python -m editor <folder> --headless --frames 2` exits 0.
- New regression test `test_closing_tab_cleans_state_and_closes_box`:
  opens a box tab, deletes the tab the way DearPyGUI does, reconciles, and
  asserts the state entry is gone, the box is `closed`, and the active tab is
  back to `root`.
- Mutation check: with `_reconcile_tabs()` forced to a no-op, the test fails on
  the stale `tab-<box_id>` entry, so the test can actually fail.

## Notes

- Reconciling is lazy (on the next state access or tab switch), not instant.
  That is enough because every user gesture that reads tab state reconciles.
- No other tab-state removal call sites were changed.
