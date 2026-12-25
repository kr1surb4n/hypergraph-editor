"""Nothing is lost: damaged saves, vanished files, renamed files, unknown fields, other programs."""

import json
import os

import pytest

from workspace_shell_dpg.canvas_state import ShellCanvasData
from workspace_shell_dpg.folder_scene import build_folder_scene
from workspace_shell_dpg.persistence import CanvasFile, load_shell_canvas, save_shell_canvas
from workspace_shell_dpg.scene import Scene, SceneCard


# Where the canvas of a folder is saved.
def sidecar(folder):
    return folder / ".canvas" / "shell_canvas.json"


# Open a folder the way the shell does: load, then merge with what is on disk.
def open_folder(folder):
    file = CanvasFile(folder)
    data = file.load()
    data.scene = build_folder_scene(folder, data.scene)
    return file, data


# Move one card and save, to have something worth keeping.
def save_with_moved(folder, name, x):
    file, data = open_folder(folder)
    data.scene.card_by_id(name).x = x
    file.save(data)


# A file that vanishes leaves the canvas, but its place is kept until it returns.
def test_vanished_file_gets_its_place_back(tmp_path):
    (tmp_path / "a.txt").write_text("a")
    save_with_moved(tmp_path, "fs:a.txt", 777)
    (tmp_path / "a.txt").unlink()
    file, data = open_folder(tmp_path)
    assert data.scene.find_card("fs:a.txt") is None
    # A save in between must not forget it.
    file.save(data)
    (tmp_path / "a.txt").write_text("again")
    _file, data = open_folder(tmp_path)
    assert data.scene.card_by_id("fs:a.txt").x == 777


# A renamed file keeps its place, and its group still holds it.
def test_renamed_file_is_followed(tmp_path):
    for name in ("old.txt", "other.txt"):
        (tmp_path / name).write_text(name)
    file, data = open_folder(tmp_path)
    data.scene.card_by_id("fs:old.txt").x = 777
    data.scene.cards.append(SceneCard("g", 0, 0, 180, 80, kind="group", members=("fs:old.txt", "fs:other.txt")))
    file.save(data)
    (tmp_path / "old.txt").rename(tmp_path / "new.txt")
    _file, data = open_folder(tmp_path)
    card = data.scene.card_by_id("fs:new.txt")
    assert (card.x, card.label, card.source_path) == (777, "new.txt", "new.txt")
    assert data.scene.card_by_id("g").members == ("fs:new.txt", "fs:other.txt")
    assert data.scene.parked == []


# A new file that happens to reuse a deleted file's disk slot is not mistaken for it.
def test_a_different_file_is_not_taken_for_a_rename(tmp_path):
    (tmp_path / "old.txt").write_text("old")
    save_with_moved(tmp_path, "fs:old.txt", 777)
    old = os.stat(tmp_path / "old.txt")
    (tmp_path / "old.txt").rename(tmp_path / "new.txt")
    # Same slot, but written at another time: not the same file as far as we can tell.
    os.utime(tmp_path / "new.txt", ns=(old.st_atime_ns, old.st_mtime_ns + 5_000_000_000))
    _file, data = open_folder(tmp_path)
    assert data.scene.card_by_id("fs:new.txt").x != 777
    assert [card.placement_id for card in data.scene.parked] == ["fs:old.txt"]


# Hidden, grouped and copied cards come back as they were.
def test_new_card_fields_survive(tmp_path):
    scene = Scene(
        cards=[
            SceneCard("n1", 1, 2, 160, 80, kind="note", hidden=True, origin={"canvas": "x", "element": "n0"}),
            SceneCard("n2", 3, 4, 160, 80, kind="note"),
            SceneCard("g", 5, 6, 180, 80, kind="group", label="G", representation_id="group", members=("n1", "n2"), collapsed=True),
        ]
    )
    save_shell_canvas(tmp_path, scene)
    assert load_shell_canvas(tmp_path).scene.cards == scene.cards


# Fields written by a newer version are carried along, not dropped.
def test_unknown_fields_survive_a_round_trip(tmp_path):
    save_shell_canvas(
        tmp_path,
        Scene(cards=[SceneCard("n1", 0, 0, 160, 80, kind="note"), SceneCard("p", 0, 0, 200, 140, kind="portal", portal={})]),
    )
    document = json.loads(sidecar(tmp_path).read_text())
    document["future"] = {"a": 1}
    document["cards"][0]["glow"] = "blue"
    document["portals"][0]["tilt"] = 3
    sidecar(tmp_path).write_text(json.dumps(document))
    save_shell_canvas(tmp_path, load_shell_canvas(tmp_path))
    again = json.loads(sidecar(tmp_path).read_text())
    assert (again["future"], again["cards"][0]["glow"], again["portals"][0]["tilt"]) == ({"a": 1}, "blue", 3)


# A damaged save opens as a plain folder, says so, and is kept when we save over it.
@pytest.mark.parametrize("content", ["{ cut in ha", "[]", '{"version": 99}', '{"version": 3, "cards": [{"x": "wide"}]}', '{"version": 3, "cards": 5}', "\x00\x01"])
def test_damaged_save_is_kept_aside(tmp_path, content):
    (tmp_path / "a.txt").write_text("a")
    sidecar(tmp_path).parent.mkdir()
    sidecar(tmp_path).write_text(content)
    file, data = open_folder(tmp_path)
    assert file.problem
    assert data.scene.find_card("fs:a.txt") is not None
    # Only looking changes nothing.
    assert sidecar(tmp_path).read_text() == content
    file.save(data)
    kept = [p for p in sidecar(tmp_path).parent.iterdir() if "kept" in p.name]
    assert [p.read_text() for p in kept] == [content]
    assert load_shell_canvas(tmp_path).scene.find_card("fs:a.txt") is not None


# When another program saved in the meantime, its version is kept too.
def test_save_from_another_program_is_kept_aside(tmp_path):
    file, data = open_folder(tmp_path)
    data.scene.cards.append(SceneCard("mine", 0, 0, 160, 80, kind="note"))
    file.save(data)
    save_shell_canvas(tmp_path, Scene(cards=[SceneCard("theirs", 0, 0, 160, 80, kind="note", note_text="longer text")]))
    kept_as = file.save(data)
    assert kept_as is not None and "theirs" in kept_as.read_text()
    assert "mine" in sidecar(tmp_path).read_text()
    # Our own next save is not mistaken for someone else's.
    assert file.save(data) is None


# A bad number in one card does not take the canvas down with it.
def test_not_a_number_is_refused_on_load(tmp_path):
    sidecar(tmp_path).parent.mkdir()
    sidecar(tmp_path).write_text('{"version": 3, "cards": [{"placement_id": "n", "x": NaN, "kind": "note"}]}')
    file = CanvasFile(tmp_path)
    file.load()
    assert file.problem


# A save that cannot finish leaves the old one whole and no debris.
def test_failed_save_leaves_the_old_file(tmp_path):
    save_shell_canvas(tmp_path, Scene(cards=[SceneCard("n1", 0, 0, 160, 80, kind="note")]))
    before = sidecar(tmp_path).read_text()
    with pytest.raises(TypeError):
        save_shell_canvas(tmp_path, ShellCanvasData(scene=Scene(), canvas={"bad": object()}))
    assert sidecar(tmp_path).read_text() == before
    assert len(list(sidecar(tmp_path).parent.iterdir())) == 1
