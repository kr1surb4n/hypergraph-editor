# Instructions for fixing toolbar visibility (I2)

## Goal
Make the toolbar visible so users can see and click the "Add Note" and "Add Box" buttons.

## Root Cause
Node editor draws at position [0,0] with large size, covering the toolbar group that floats above it.

## Fix Plan
Ensure the toolbar group is drawn before the node editor and that the node editor starts below the toolbar.

## Steps
1. In `open_canvas()`, after creating the toolbar group, set the node editor's position to start below the toolbar (e.g., y = toolbar_height + 10).
2. Verify with a layout probe that the toolbar has non-zero size and the node editor starts below it.
3. Add a unit test that verifies the toolbar is visible and the node editor starts below it.

## Steps in Detail
1. In `editor/window.py`, after creating the toolbar group (`with dpg.group(horizontal=True, tag="toolbar_group"):`), add:
   ```python
   dpg.add_node_editor(tag="ed", pos=[0, 80], width=-1, height=-1)
   ```
   This positions the node editor below the toolbar (assumes toolbar height ≈ 20px).
   ```
   dpg.add_node_editor(tag="ed", pos=[0, 80], width=-1, height=-1)
   ```
2. Add a layout probe test that verifies:
   - The toolbar group has a non-zero size.
   - The node editor's y-coordinate is greater than the toolbar's y + toolbar height + 5.
3. Add a unit test `test_toolbar_is_visible_and_node_editor_not_overlapping` in `hypergraph-easy-library/tests/unit/test_window.py` that:
   - Loads the fixture.
   - Gets the toolbar group's rect and size.
   - Gets the node editor's rect and size.
   - Asserts toolbar size > 0.
   - Asserts node editor's y-coordinate is greater than toolbar's y + toolbar height + 5.

## Test Code Sketch
```python
def test_toolbar_is_visible_and_node_editor_not_overlapping(live_folder):
    c = load(live_folder)
    # Get toolbar group rect
    toolbar_min = dpg.get_item_rect_min("toolbar_group")
    toolbar_size = dpg.get_item_rect_size("toolbar_group")
    # Get node editor rect
    node_min = dpg.get_item_rect_min("ed")
    node_size = dpg.get_item_rect_size("ed")
    # Assertions
    assert toolbar_size[0] > 0 and toolbar_size[1] > 0, "Toolbar not visible"
    assert node_min[1] > toolbar_min[1] + toolbar_size[1] + 5, "Node editor overlaps toolbar"
```

## Code Change Summary
- Modify `open_canvas()` in `editor/window.py` to set node editor position after toolbar group creation.
- Add layout probe test and unit test in `tests/unit/test_window.py`.

## Commit Message Template
```
chore(window): fix toolbar visibility (I2)

- ensure node editor starts below toolbar group
- add layout probe test and unit test verifying toolbar visibility and node editor positioning
```