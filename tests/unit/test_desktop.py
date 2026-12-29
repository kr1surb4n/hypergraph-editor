"""What the system knows about files: types, programs and icons."""

import time

import pytest
from workspace_shell_dpg import desktop as module
from workspace_shell_dpg.desktop import Desktop
from workspace_shell_dpg.drawing import Picture, draw_canvas
from workspace_shell_dpg.menu import build_context_menu, open_with_command
from workspace_shell_dpg.session import CanvasSession

SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16"><rect width="16" height="16" fill="red"/></svg>'


# Write a program that the system knows.
def program(folder, name, words):
    (folder / "applications").mkdir(parents=True, exist_ok=True)
    (folder / "applications" / f"{name}.desktop").write_text(f"[Desktop Entry]\nType=Application\nName={name.title()}\n{words}\n[Desktop Action new]\nName=Other\nExec=other\n")


# Make a small system of its own: types, three programs, a choice of the user, and a theme with two icons.
@pytest.fixture
def system(tmp_path):
    data, config = tmp_path / "data", tmp_path / "config"
    (data / "mime").mkdir(parents=True)
    (data / "mime/globs2").write_text("# types\n60:text/x-python:*.py\n50:text/x-other:*.py\n50:image/png:*.png\n50:text/x-makefile:Makefile\n50:text/x-readme:README*\n50:application/x-tar-gz:*.tar.gz\n50:application/gzip:*.gz\n")
    (data / "mime/subclasses").write_text("text/x-python text/plain\n")
    (data / "mime/generic-icons").write_text("text/x-python:text-x-script\n")
    show = tmp_path / "show.sh"
    show.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > {tmp_path}/shown\n')
    show.chmod(0o755)
    program(data, "editor", f'Exec="{show}" --new %F\nMimeType=text/plain;')
    program(data, "python", f"Exec={show} --icon %i %u\nMimeType=text/x-python;")
    program(data, "gone", "Exec=/nowhere/at-all %f\nTryExec=/nowhere/at-all\nMimeType=text/x-python;")
    program(data, "hidden", f"Exec={show}\nMimeType=text/x-python;\nHidden=true")
    config.mkdir()
    (config / "mimeapps.list").write_text("[Default Applications]\ntext/x-python=missing.desktop;editor.desktop;\n")
    icons = data / "icons/Mine/16x16/mimetypes"
    icons.mkdir(parents=True)
    (data / "icons/Mine/index.theme").write_text("[Icon Theme]\nName=Mine\nInherits=hicolor\nDirectories=16x16/mimetypes\n[16x16/mimetypes]\nSize=16\n")
    for name in ("text-x-script", "folder"):
        (icons / f"{name}.svg").write_text(SVG)
    return Desktop({"XDG_DATA_HOME": str(data), "XDG_DATA_DIRS": "", "XDG_CONFIG_HOME": str(config), "XDG_CONFIG_DIRS": "", "HOME": str(tmp_path), "PATH": "/usr/bin:/bin"}, theme="Mine")


def test_types(system, tmp_path):
    for name, kind in (("a.py", "text/x-python"), ("A.PNG", "image/png"), ("Makefile", "text/x-makefile"), ("README.old", "text/x-readme"), ("a.tar.gz", "application/x-tar-gz")):
        assert system.type_of(tmp_path / name) == kind
    # What no name tells, the first bytes tell.
    (tmp_path / "words").write_text("hello")
    (tmp_path / "base").write_bytes(b"SQLite format 3\0rest")
    assert system.type_of(tmp_path / "base") == "application/vnd.sqlite3"
    (tmp_path / "bytes").write_bytes(b"\x00\x01")
    assert system.type_of(tmp_path / "words") == "text/plain" and system.type_of(tmp_path / "bytes") == "application/octet-stream" and system.type_of(tmp_path) == "inode/directory"


# The choice of the user comes first; programs that are not there are left out.
def test_programs(system, tmp_path):
    assert [one.name for one in system.programs_for(tmp_path / "a.py")] == ["Editor", "Python"]
    assert [one.name for one in system.programs_for(tmp_path / "a.png")] == []


# The program gets the path as one word, whatever stands in the name.
def test_start(system, tmp_path):
    path = tmp_path / "my $(file); é.py"
    path.write_text("x")
    # Wait until the program wrote what it was given.
    def shown():
        for _wait in range(200):
            if (tmp_path / "shown").exists() and (words := (tmp_path / "shown").read_text()):
                (tmp_path / "shown").unlink()
                return words.splitlines()
            time.sleep(0.01)

    editor, python = system.programs_for(path)
    system.start(editor, path)
    assert shown() == ["--new", str(path)]
    system.start(python, path)
    assert shown() == ["--icon", path.as_uri()]


# Programs for the terminal are started in one.
def test_terminal(system, tmp_path):
    program(tmp_path / "data", "vim", "Exec=sh %f\nTerminal=true\nMimeType=image/png;")
    fresh = Desktop({**system.env, "PATH": f"{tmp_path}:/bin"}, theme="Mine")
    (tmp_path / "x-terminal-emulator").write_text("#!/bin/sh\n")
    (tmp_path / "x-terminal-emulator").chmod(0o755)
    [vim] = fresh.programs_for(tmp_path / "a.png")
    assert fresh.words_for(vim, tmp_path / "a.png") == [str(tmp_path / "x-terminal-emulator"), "-e", "sh", str(tmp_path / "a.png")]


def test_icons(system, tmp_path):
    icon = system.icon_of(tmp_path / "a.py")
    assert icon is not None and icon.suffix == ".png" and icon == system.icon_of(tmp_path / "b.py") and system.icon_of(tmp_path / "a.png") is None
    assert system.icon_of(tmp_path) is not None


# The menu offers the programs, and choosing one starts it; the card shows the icon.
def test_on_the_canvas(system, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "desktop", lambda: system)
    (tmp_path / "w").mkdir()
    (tmp_path / "w/a.py").write_text("x")
    session = CanvasSession(tmp_path / "w")
    card = session.scene.find_card("fs:a.py")
    assert any(isinstance(op, Picture) for op in draw_canvas(session, 800, 600))
    menu = build_context_menu(card, session.registry, programs=session.programs_for(card))
    item = next(item for section in menu.sections for item in section.items if item.id == "open_with")
    assert [one.label for one in item.items] == ["Editor (usual)", "Python"]
    assert open_with_command("fs:a.py", "python.desktop").payload["program"] == "python.desktop"
    assert session.open_with(card, "python.desktop") and "Python" in session.message
    assert not session.open_with(card, "no.desktop")
    session.close()
