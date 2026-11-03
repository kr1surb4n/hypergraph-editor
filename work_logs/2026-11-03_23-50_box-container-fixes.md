# Task: Box Container Feature Fixes

## User Prompt
> all things on box are not working properly. make the box be container to inner children. then we talk about finishingh

## Issues Found & Fixed

### 1. Box Drag - Incorrect Child Movement
**Bug:** `_drag_container_children()` added drag delta to children's **relative** coordinates.
**Problem:** Children have relative coords (0,0) inside box. Adding delta to relative coords made them drift away from box origin when box was dragged.
**Fix:** Removed `_drag_container_children()`. Box drag only moves the box itself via `actions.drag()`. Children stay at relative coords; their absolute position is computed at draw time by `_absolute_draw_pos()` which adds box position.

### 2. Resize Clamping - Unused Parameters
**Bug:** `_clamp_child_to_box()` took `box_x, box_y` but didn't use them (child coords are already relative).
**Fix:** Cleaned up function signature to only take `box_w, box_h`. Updated call sites.

### 3. Child Drag Clamping - Already Correct
`_drag_with_clamp()` correctly:
- Computes element absolute position: `relative + box_position`
- Adds drag delta
- Clamps to box bounds (absolute)
- Converts back to relative: `clamped_absolute - box_position`

### 4. Box Resize Clamping - Already Correct
`_clamp_children_to_box()` correctly clamps children's relative coords to `[0, box_w] x [0, box_h]`.

## Verification
- All 78 library tests pass
- All 3 editor smoke tests pass
- Manual simulation confirms:
  - Box drag: box moves, children stay at relative (0,0), appear at new box position
  - Child drag: clamped to box interior bounds
  - Box resize: children clamped to new bounds

## Files Changed
- `editor/window.py`: Fixed `_on_mouse_release`, removed `_drag_container_children`, cleaned up `_clamp_child_to_box`