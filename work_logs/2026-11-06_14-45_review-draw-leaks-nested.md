# Work Log: 2026-11-06 14:45 - Bug Review: Draw Leaks and Nested Offsets

Continued the project bug review after the box-tab fix. Each bug was reproduced,
fixed, and covered by a regression test that fails without the fix.

## Bug 1: Every redraw leaked DearPyGUI items

### Evidence
Drawing a 2-element canvas repeatedly with the old code:
```
after redraw 1: items=30
after redraw 2: items=50
after redraw 3: items=70
after redraw 4: items=90
```
`_draw_node` created a new `dpg.theme()` and a new `dpg.item_handler_registry()`
per node on every draw and never deleted them. Tab switches, open-box drags, and
opening boxes all call `_redraw()`, so the item count grew without bound.

### Fix (`editor/window.py`)
- Added fixed tags `THEME_OPEN_BOX`, `THEME_DEFAULT_NODE`, `RESIZE_REGISTRY`.
- `_apply_open_box_theme` / `_apply_default_node_theme` create the tagged theme
  once (`dpg.does_item_exist` guard) and then only bind it.
- `_bind_resize_handler` creates one shared registry; a single
  `_on_node_resize` handler resolves the node's tab and element from `sender`.
- After the fix the item count stays flat at 20 across repeated redraws.
- Regression test: `test_redraw_does_not_leak_items`.

## Bug 2: Nested open boxes were drawn at the wrong position

### Evidence
For `root/A/B/c.txt`, with A at (100,100), B at (10,10) relative to A, and c at
(50,50) relative to B:
```
absolute computed: (60.0, 60.0)
expected (A+B+c):  (160.0, 160.0)
```
`_absolute_draw_pos` added only the immediate container's position. A box inside
an open box missed the outer box's offset.

### Fix (`editor/window.py`)
- `_absolute_draw_pos` now walks the open-container chain via
  `_find_container_box`, adding each container's position until there is no
  outer container or a cycle is detected.
- Regression test: `test_absolute_draw_pos_nested_boxes` (fails with 60 vs 160
  when the walk stops after the first container).

## Verification
- `./tasks.sh test` -> 82 passed.
- Real startup: `python -m editor <folder> --headless --frames 2` exits 0.
- Mutation checks: the nested test fails when the container walk is cut to one
  level, and the leak was measured growing on the old code, so both tests can
  actually fail.

## Notes
- `_bind_resize_handler` keeps its `element_id` argument for the call site but the
  shared handler resolves the element from the node tag.
- Remaining known limitation (not addressed here): native tab close leaves stale
  `_STATE["tabs"]` entries and does not clean up state.
