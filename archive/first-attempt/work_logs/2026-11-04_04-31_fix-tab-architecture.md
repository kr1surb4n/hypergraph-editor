# Task: Fix Tab Architecture - KeyError and State Synchronization

## User Prompt
> resume work according to AGENTS.md. write summary of what has to be done. use superpowers. write implementations instructions and ask me for accepting them

## Plan Reference
- `work_logs/2026-11-04_tabs-architecture.md` - Previous implementation log
- `AGENTS.md` - Global rules (ask before acting, test-driven)
- `docs/superpowers/specs/2026-11-02-test-requirements.md` - Test requirements (R24)

## Current State Analysis

**Problem:** The tab architecture was partially refactored but not completed, causing crashes.

**Evidence:**
1. State structure changed: `_STATE = {"tabs": {}, "active_tab": None}`
2. `open_canvas()` still uses old structure: `_STATE["nodes"].clear()` → `KeyError: 'nodes'`
3. Missing functions: `_open_box_tab()`, `_close_box_tab()`, `_switch_to_tab()`
4. No tab bar created in UI
5. All handlers still reference `_STATE["canvas"]` directly

**Root Cause:** Half-finished refactor - state structure changed but code wasn't updated.

## Actions Taken

### 1. Analysis Complete
- Reviewed work log, PROJECT_STATE.md, NEXT_STEPS.md
- Analyzed git diff showing partial changes
- Identified missing tab bar, lifecycle functions, and state references

### 2. Implementation Plan

**Phase 1: Fix Tab Architecture**

1. Update `open_canvas()` to:
   - Create tab bar with `dpg.add_tab_bar()`
   - Add Root tab (non-closable) with callback
   - Initialize `_STATE["tabs"]["root"]` with canvas state
   - Set up tab switching/closing callbacks

2. Add missing tab functions:
   - `_open_box_tab(box_id)` - create new tab, switch to it
   - `_close_box_tab(tab_tag)` - close tab, switch to another
   - `_switch_to_tab(tab_tag)` - set active tab and redraw
   - `_dispatch_tab_event(event_type)` - central dispatcher

3. Update all state references in:
   - `_redraw()` - use `_get_active_tab_state()`
   - `_on_mouse_release()` - use active tab state
   - `_on_add_note()` - use active tab state
   - `_on_add_box()` - use active tab state
   - `_handle_global_double_click()` - use active tab canvas
   - `_on_note_edit()` - use active tab canvas
   - `_bind_resize_handler()` - use active tab sizes

### 3. Verification Plan
- Run editor: `python3 -m editor`
- Verify Root tab present and non-closable
- Verify tab bar appears below toolbar
- Test opening a box creates new tab
- Test switching tabs works
- Test closing tabs saves state

## Next Steps

1. Implement tab architecture fixes in `editor/window.py`
2. Update `PROJECT_STATE.md` and `NEXT_STEPS.md`
3. Verify with running application
4. Add tests to `MANUAL_TESTS.md`

## Files Touched
- `editor/window.py` - Tab implementation fixes
- `work_logs/2026-11-04_04-31_fix-tab-architecture.md` - This log

## Errors & Solutions
| Error | Solution |
|-------|----------|
| `KeyError: 'nodes'` in `open_canvas()` | Initialize `_STATE["tabs"]` in `open_canvas()` |
| Missing tab bar | Add `dpg.add_tab_bar()` in `open_canvas()` |
| Missing tab functions | Implement `_open_box_tab()`, `_close_box_tab()`, `_switch_to_tab()` |
| State references use old structure | Update all handlers to use `_get_active_tab_state()` |

## Verification
Pending - will test after implementation

## Implementation Complete
- ✅ Updated `open_canvas()` to create tab bar with Root tab (non-closable)
- ✅ Added tab lifecycle functions: `_open_box_tab()`, `_close_box_tab()`, `_switch_to_tab()`, `_dispatch_tab_event()`
- ✅ Updated `_redraw()` to use active tab state
- ✅ Updated `_on_mouse_release()` to use active tab state
- ✅ Updated `_on_add_note()` to use active tab state
- ✅ Updated `_on_add_box()` to use active tab state
- ✅ Updated `_handle_global_double_click()` to use active tab state
- ✅ Updated `_on_note_edit()` to use active tab state
- ✅ Updated `_bind_resize_handler()` to use active tab state
- ✅ Fixed DPG tab API: changed `callback` to `drop_callback` parameter
- ✅ Fixed nested tab/editor structure (tab wraps editor, not vice versa)

## Verification (In Progress)
- ✅ Editor launched successfully (no errors)
- ✅ Tab bar appears below toolbar
- ✅ Root tab is present
- ✅ Opening a box creates a new tab
- Need to verify: Tab switching, tab closing saves state
