"""Opening a file with a program of the system, from the real menu."""

from harness import ShellWindow


# A program that only writes down what it was given stands for a real one.
def test_open_with(screen, world, tmp_path_factory, monkeypatch):
    place = tmp_path_factory.mktemp("system")
    (place / "applications").mkdir()
    (place / "show.sh").write_text(f'#!/bin/sh\nprintf "%s" "$1" > {place}/shown\n')
    (place / "show.sh").chmod(0o755)
    (place / "applications/show.desktop").write_text(f"[Desktop Entry]\nType=Application\nName=Show it\nExec={place}/show.sh %f\nMimeType=text/plain;\n")
    (place / "applications/mimeapps.list").write_text("[Default Applications]\ntext/plain=show.desktop\n")
    monkeypatch.setenv("XDG_DATA_HOME", str(place))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(place / "none"))
    window = ShellWindow(screen, world)
    try:
        window.choose(90, 90, "Open with …")
        window.press("Show it (usual)")
        window.wait_for(lambda: (place / "shown").exists() and (place / "shown").read_text() == str(world / "alpha.txt"), "the started program")
        window.wait_for(lambda: window.sees("in Show it"), "the message")
    finally:
        window.close()
