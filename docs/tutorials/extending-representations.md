# Add a new way to show a card

Example: a **Word count** look for files. Three small edits. The menu, saving, undo and portals pick it up by themselves.

## 1. Say what it is

In `src/workspace_shell_dpg/representation_defaults.py`, next to the other specs:

```python
# The look that shows how many words a file has.
WORD_COUNT_SPEC = RepresentationSpec(
    id="word_count",
    label="Word count",
    applicable=_applies_to_file_backed,
    priority=10,
    view_kind="word_count",
)
```

`id` is written into the save file, so do not change it later. `applicable` decides which cards offer it.

## 2. Register it

In `default_registry()` in the same file:

```python
    registry.register(WORD_COUNT_SPEC)
```

## 3. Draw it

In `_draw_body()` in `src/workspace_shell_dpg/drawing.py`, before the `else`:

```python
    elif look == "word_count":
        path = folder / (card.source_path or "")
        text = f"{len(path.read_text(errors='replace').split())} words" if path.is_file() else "Not a file"
```

Return plain text or add boxes with the pen. Never import DearPyGUI here; `painter_dpg.py` does the painting.
For anything slow, keep the result in a cache keyed by path, time and size, as `preview.py` does. This code runs on every redraw.

## 4. Prove it

Test first, in `tests/unit/test_drawing.py`:

```python
from workspace_core.representations import set_representation_command


# The word count look counts the words of the file.
def test_word_count(session):
    session.run(set_representation_command("fs:a.txt", "word_count"))
    assert "1 words" in [op.text for op in draw(session) if isinstance(op, Words)]
```

Then `./tasks.sh test`.

## Add an action instead

1. A handler in `SceneState` (`scene_state.py`) and a line in `_HANDLERS`. Undo works without extra code.
2. A command builder and an `_entry(...)` in `menu.py`.
3. If it changes data on another canvas, give the command the scope `SHARED_DATA`, so the read-only rule applies.
