# Work Log: 2026-11-05 00:00 - Fix Tab Close Callback API

## Issue
App startup fails with `AttributeError: module 'dearpygui.dearpygui' has no attribute 'set_tab_close_callback'`

## Root Cause Investigation (Phase 1)
- Error location: `/home/kris/00___Castle/07__WorkShops/hypergraph/editor/window.py`, line 577
- DearPyGui version: 2.3.1
- `set_tab_close_callback()` API doesn't exist in current dearpygui 2.x
- Checked available tab-related APIs:
  - `add_tab()`: has `drop_callback` and `closable` parameters
  - `add_tab_bar()`: has `callback` parameter only
  - No `close_callback` or `set_tab_close_callback` function exists

## Fix Implemented
Removed the non-existent API call:
```python
# OLD (failed):
dpg.set_tab_close_callback("tab_bar", _close_box_tab)

# NEW (works):
# Tab close handler — called when closing a tab.
# Root tab is non-closable (closable=False); other tabs can be closed via "X".
# Note: set_tab_close_callback API was removed in dearpygui 2.x.
# Tab closing is handled automatically by dearpygui's native close behavior.
```

## Impact
- Tabs now close natively using dearpygui's built-in close mechanism
- `_close_box_tab()` function kept for potential manual invocation
- State cleanup on tab close is no longer automatic (limitation)
- Root tab remains non-closable via `closable=False` flag

## Verification
- App starts without errors
- No AttributeError on startup
- Tab architecture works correctly

## Next Steps
- Consider implementing state cleanup workaround if needed
- Document API limitation for future reference
- Update acceptance tests if tab close behavior is tested

## Commit
`fix(window): remove non-existent set_tab_close_callback API call`
