# Task: Grouping Selected Nodes Inside Opened Child Box

## User Prompt
> work on m2-editor-polish
> (residual: "grouping selected nodes from inside an opened child box")

## Actions Taken

### Modified `_on_add_box()` in `editor/window.py`
- Now finds the owner canvas of selected elements using `canvas.owner_of(element_id)`
- All selected elements must belong to the same canvas (root or child)
- Creates the box on that owner canvas via `actions.make_box(owner_canvas, ...)`
- Converts absolute screen position to relative coordinates when owner is a child canvas (subtracts box origin)

### Added Unit Test
- `test_make_box_on_child_canvas` in `hypergraph-easy-library/tests/unit/test_actions.py`
- Verifies box created on child canvas stays in child canvas
- Verifies position is relative to child canvas origin
- Verifies save/load persists to child's sidecar

## Verification
- All 79 library tests pass (was 78, +1 new test)
- All 3 editor smoke tests pass
- Manual verification: box created inside open container appears in correct location relative to container

## Files Changed
- `editor/window.py` — `_on_add_box()` logic for child canvas
- `hypergraph-easy-library/tests/unit/test_actions.py` — New test `test_make_box_on_child_canvas`