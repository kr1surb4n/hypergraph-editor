"""Rules of this project that a computer can check."""

import ast
from pathlib import Path

import pytest

from workspace_core.commands import Command, CommandScope
from workspace_shell_dpg.menu import add_note_command, allow_editing_command, hide_command, move_command, remove_command, set_note_text_command
from workspace_shell_dpg.session import CanvasSession

SOURCE = Path(__file__).parents[2] / "src"
FILES = sorted(SOURCE.rglob("*.py"))


# Only the thin window files may know the window toolkit, and nobody uses its node editor.
@pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)
def test_toolkit_stays_in_the_window_files(path):
    text = path.read_text()
    assert "node_editor" not in text
    if not path.stem.endswith("_dpg"):
        assert "import dearpygui" not in text and "from dearpygui" not in text


# Every function has a plain comment above it.
@pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)
def test_every_function_is_explained(path):
    lines = path.read_text().splitlines()
    for node in ast.walk(ast.parse("\n".join(lines))):
        if isinstance(node, ast.FunctionDef):
            # The comment may stand above the function or above its decorators.
            starts = [node.lineno, *(item.lineno for item in node.decorator_list)]
            above = [lines[start - 2].strip() for start in starts if start > 1]
            assert any(line.startswith("#") for line in above), f"{path.name}: {node.name}"


# Describe every file outside the .canvas folders by its content and time.
def _outside(world):
    return {
        str(path.relative_to(world)): (path.read_bytes() if path.is_file() else None, path.stat().st_mtime_ns if path.is_file() else 0)
        for path in world.rglob("*")
        if ".canvas" not in path.parts
    }


# Whatever is done on a canvas, the user's own files stay exactly as they were.
def test_user_files_are_never_touched(session, world, add_portal):
    other = CanvasSession(world / "sub")
    other.run(add_note_command(0, 0, placement_id="idea", note_text="x"))
    other.flush()
    before = _outside(world)
    session.reload()
    add_portal(session, "sub")
    sub = (world / "sub").resolve()
    for name in ("idea", "fs:inner.txt"):
        assert session.use_here(session.canvas_of(sub).card_by_id(name), sub, (0, 0)).ok
        link = session.scene.cards[-1].placement_id
        session.run(allow_editing_command(link, True))
        session.run(set_note_text_command(link, "changed", linked=True))
        session.make_real_copy(session.scene.card_by_id(link))
    session.run(move_command(["fs:a.txt"], 5, 5))
    session.run(hide_command(["fs:a.txt"]))
    session.run(remove_command(["fs:a.txt"]))
    session.run(Command("set_label", CommandScope.VIEW_LOCAL, True, {"placement_id": "fs:a.txt", "label": "renamed"}))
    session.enter(sub)
    session.flush()
    assert _outside(world) == before
