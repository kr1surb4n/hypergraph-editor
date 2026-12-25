# Task: Container Feature Tasks 2-4 (View Implementation)

## User Prompt
> do accordingly to AGENTS.md

## Plan Reference
- `docs/superpowers/plans/2026-11-03-container-feature.md` — 4-task implementation plan
- `CONTAINER_FEATURE_PLAN.md` — Detailed technical approach

## Actions Taken

### Task 2: View — Drag callback on open box moves children together
1. Modified `_on_mouse_release()` in `editor/window.py` to detect when an open box is dragged
2. Added `_drag_container_children()` helper that moves all container children by the same delta
3. When an open box (representation="open") is dragged, it now moves all its children together, maintaining their relative positions
4. Container tracking via `Canvas.containers` dict (box_id -> set of child_ids) used to find children

### Task 3: Constraints — Clamp child drag to box bounds
1. Added `_find_container_box()` to check if a dragged element belongs to an open container
2. Added `_drag_with_clamp()` that constrains child movement to stay within box interior
3. Clamping accounts for child size: child must stay fully inside box bounds
4. If child larger than box, centers it within the box
5. Children's positions stored as relative coords (relative to box origin) in the model

### Task 4: Resize — Extend resize handler to clamp children
1. Modified `_bind_resize_handler()` to capture old box dimensions before resize
2. Added `_clamp_children_to_box()` called when open box is resized
3. Added `_clamp_child_to_box()` to clamp each child to new box bounds
4. Children clamped to stay within [0, box_w] x [0, box_h] relative to box origin
6. If child larger than new box size, centers it

### Documentation
1. Updated `MANUAL_TESTS.md` with 5 new scenarios covering:
   - Open box shows as container with children at relative origin
   - Drag open box moves children together
   - Drag child clamps to box bounds
   - Resize box clamps children
   - Close box restores absolute positions

## Errors & Solutions
| Error | Solution |
|-------|----------|
| None | All 78 tests pass on first run after each change |

## Verification
- `./tasks.sh test` — 78 tests passing
- All unit, acceptance tests pass
- Editor runs headless without errors

## Files Touched
- `editor/window.py` — Added drag handling for open boxes, child clamping, resize clamping
- `MANUAL_TESTS.md` — Added 5 new manual test scenarios for container feature

## Next Steps
- Manual testing of container feature scenarios (requires display)
- Consider adding unit tests for drag/clamp logic in test_canvas.py or test_actions.py
- Task 1 (Model) already complete; Tasks 2-4 (View) now complete