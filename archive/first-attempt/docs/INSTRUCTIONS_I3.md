# Instructions for fixing note editing (I3)

## Goal
Allow users to type text into a note node and have it persist. Currently `_draw_node` uses static `dpg.add_text`, so typing does nothing.

## Root Cause
`_draw_node` calls `dpg.add_text(text)` for all element kinds including notes. There is no input field, no callback, and no `actions.edit_note` to write the text back to the element.

## Fix Plan
1. Add `actions.edit_note(canvas, element_id, text)` in `editor/actions.py` — updates `element.data["text"]` on the note element.
2. Modify `_draw_node` in `editor/window.py` so notes use `dpg.add_input_text` with a callback that calls `actions.edit_note`, then `save_canvas`, and updates the node label.
3. Add a unit test for `edit_note` in `tests/unit/test_actions.py` (verify text changes and persists).
4. Add a unit test for `_on_note_edit` callback wiring if feasible.
5. Commit with message referencing I3.

## Steps
1. **Add `edit_note` action** in `editor/actions.py`:
   ```python
   def edit_note(canvas: Canvas, element_id: str, text: str) -> None:
       owner = canvas.owner_of(element_id)
       if owner is None:
           raise KeyError(element_id)
       element = owner.elements[element_id]
       if element.kind != "note":
           raise ValueError(f"element {element_id} is not a note")
       element.data["text"] = text
   ```
2. **Modify `_draw_node`** in `editor/window.py`: for notes, replace `dpg.add_text(text)` with `dpg.add_input_text(default_value=text, tag=f"note-{element.id}", callback=_on_note_edit_with_id)` where the callback calls `actions.edit_note(canvas, element_id, dpg.get_value(sender))`, updates the node label, and saves.
3. **Add test** in `tests/unit/test_actions.py`: create a note via `add_note`, call `edit_note`, verify `element.data["text"]` changed; save and reload to verify persistence.
4. **Run tests** — all should pass.
5. **Commit** I3.

## Test Code Sketch
```python
# R23 extended: note text is editable and persists.
def test_note_text_can_be_edited_and_persists(tmp_path):
    (tmp_path / "f.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note = add_note(c, "hello", 1.0, 2.0)
    assert note.data["text"] == "hello"
    edit_note(c, note.id, "goodbye")
    assert c.elements[note.id].data["text"] == "goodbye"
    save_canvas(c)
    assert load(tmp_path).elements[note.id].data["text"] == "goodbye"
```

## Commit Message Template
```\nchore(actions, window): make note text editable (I3)\n\n- add actions.edit_note to update note data[\"text\"]\n- _draw_node uses dpg.add_input_text for notes with callback -> edit_note + save_canvas\n- add unit test: edit_note changes text and persists across save/load\n```