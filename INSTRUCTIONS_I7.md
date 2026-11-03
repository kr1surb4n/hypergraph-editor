# Instructions for fixing note input width and box resizing (I7)

## Goal
1. Constrain the note input text field width so notes aren't "too long" (spanning the whole canvas).
2. Allow users to resize box nodes manually (drag the corner).

## Root Cause
- Notes use `dpg.add_input_text(default_value=text, ...)` with no `width` argument, so DPG sizes it to fit content or defaults to full width.
- Box nodes don't have explicit width constraints enabling DPG's built-in resize handle.

## Fix Plan
1. Add `width=200` (or similar fixed width) to `dpg.add_input_text` in `_draw_node` for notes.
2. Research DPG node resizing: `dpg.add_node` may support resize via `draggable` or DPG's built-in corner handle. Test if setting a width on the box node enables manual resize.
3. Add tests: verify input text has width set; verify box node can be resized.
4. Commit referencing I7.

## Test Code Sketch
```python
# I7: note input has bounded width
def test_note_input_has_bounded_width():
    source = Path("editor/window.py").read_text()
    assert "add_input_text" in source
    assert "width=" in source  # width constraint present

# I7: box node can be resized (if DPG supports it)
# Manual verification under Xvfb.
```

## Steps
1. Modify `_draw_node` in `editor/window.py`: add `width=` to `dpg.add_input_text` for notes.
2. Research DPG node resize: try `dpg.add_node(tag=tag, width=200)` or check if nodes auto-resize with content.
3. Add unit test for width constraint.
4. Manual test under Xvfb: type long note text, verify input doesn't span full canvas.
5. Commit referencing I7.