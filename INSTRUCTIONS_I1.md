# Instructions for fixing double-click open/close box (I1)

## Goal
Fix double-click on a box node so it opens/closes the box. Currently per-node item handlers never fire on `mvNode`. The fix replaces them with one global `add_mouse_double_click_handler` that hit-tests node rectangles.

## Root Cause
Per-node `item_handler_registry` with `add_item_double_clicked_handler` bound per node never fires on `mvNode`. A global `add_mouse_double_click_handler` does fire (confirmed: `GLOBAL_DOUBLE [306.0, 199.0]`).

## Fix Plan
1. Remove per-node `_bind_double_click()` calls from `_draw_node()`.
2. Add a global `add_mouse_double_click_handler` in `open_canvas()` alongside existing global handlers.
3. On double-click, hit-test node rectangles (`dpg.get_item_rect_min`/`get_item_rect_size`) against mouse position.
4. If a node is found and its element is a box, call `actions.open_box()`/`actions.close_box()`, then `_redraw()` and `save_canvas()`.
5. Add a test that verifies: global handler fires at mouse pos; hit-testing resolves node tag → element_id; box toggles representation.

## Steps
1. **Create failing test** documenting per-node handlers don't fire and global handler + hit-testing resolves box elements.
2. **Modify `editor/window.py`**: remove `_bind_double_click`, add global double-click handler with hit-test.
3. **Verify** test passes.
4. **Commit** with message referencing I1.

## Test Structure (pytest)
- Unit tier: `hypergraph-easy-library/tests/unit/test_window.py` (new file).
- Mock `dpg` functions or use actual small DPG context.
- Assert that a global double-click handler fires and hit-tests correctly.

## Code Changes
- Edit `editor/window.py`:
  - Remove `_bind_double_click()` function and call.
  - In `open_canvas()`, replace the per-node handler registry with a global `add_mouse_double_click_handler`.
  - Add `_handle_double_click()` hit-test function.

## Commit Message Template
```
chore(window): fix double-click open/close box via global handler (I1)

- remove per-node item_handler_registry (never fires on mvNode)
- add global add_mouse_double_click_handler with node rect hit-testing
- open/close box toggles representation, redraws, saves
```