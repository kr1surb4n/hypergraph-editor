"""The analysis in the editor: in the background, and from each sentence to its things."""

import time

import pytest
from hypergraph_library import Edge, Library, Thing
from workspace_shell_dpg.menu import build_canvas_menu, group_command, relate_command
from workspace_shell_dpg.session import CanvasSession


# Open a folder with five files in two parts, and one more relation in a folder below.
@pytest.fixture
def session(tmp_path):
    for name in "abcxy":
        (tmp_path / f"{name}.txt").write_text(name)
    (tmp_path / "sub").mkdir()
    for name in "pqr":
        (tmp_path / "sub" / f"{name}.txt").write_text(name)
    Library(tmp_path / "sub").change(put=[Edge("s1", "relation", "in sub", ("fs:p.txt", "fs:q.txt", "fs:r.txt"))], things=[Thing("fs:p.txt", "file", "p.txt")])
    session = CanvasSession(tmp_path)
    for ends, word in ((("a", "b"), "one"), (("b", "c"), "two"), (("x", "y"), "far")):
        assert session.run(relate_command([f"fs:{name}.txt" for name in ends], word)).ok
    yield session
    session.close()


# Wait for the answer.
def answer(session):
    assert session.analyse()
    assert not session.analyse() and "already" in session.message
    until = time.time() + 30
    while session.tick() is False or session.findings is None:
        assert time.time() < until, "it took too long"
        time.sleep(0.02)
    return {one["kind"]: one for one in session.findings}


# What is not saved yet counts too, and so do the folders below.
def test_findings(session):
    found = answer(session)
    assert found["size"]["words"].startswith("8 things are joined by 4 relations.")
    assert found["parts"]["number"] == 3
    # A choice leads to the things: they are chosen and in sight.
    session.show_finding(found["between"], 800, 600)
    assert [card.placement_id for card in session.scene.cards if card.selected] == ["fs:b.txt"]
    session.show_finding(found["parts"], 800, 600)
    chosen = {card.placement_id for card in session.scene.cards if card.selected}
    assert chosen and ("other folder" in session.message) == (len(chosen) < len(found["parts"]["things"]))


# When everything it speaks of is in another folder, the way leads there.
def test_other_folder(session, tmp_path):
    answer(session)
    session.show_finding({"things": ["sub//fs:q.txt", "sub//fs:r.txt"], "relations": [], "words": ""}, 800, 600)
    assert session.folder == tmp_path / "sub"
    assert {card.placement_id for card in session.scene.cards if card.selected} == {"fs:q.txt", "fs:r.txt"}


# A group joins its members, and what stands only on the canvas is there too.
def test_groups(session):
    session.run(group_command(["fs:a.txt", "fs:x.txt"], "Together"))
    assert "1 group" in answer(session)["size"]["words"] and answer(session)["parts"]["number"] == 2


# Without the libraries the window says how to get them.
def test_without_libraries(session, monkeypatch, tmp_path):
    fake = tmp_path / "fake"
    fake.mkdir()
    (fake / "xgi.py").write_text("raise ModuleNotFoundError('no xgi')")
    (fake / "hypernetx.py").write_text("raise ModuleNotFoundError('no hypernetx')")
    monkeypatch.setenv("PYTHONPATH", str(fake))
    assert session.analyse()
    until = time.time() + 30
    while "pip install" not in session.message:
        assert time.time() < until, session.message
        session.tick()
        time.sleep(0.02)
    assert session.findings is None


# The entry is in the menu of the canvas.
def test_menu():
    assert "analyse" in {item.id for section in build_canvas_menu(0, 0).sections for item in section.items}


# The frame of a class diagram is only a view; its arrows count.
def test_diagram(session, tmp_path):
    (tmp_path / "code.py").write_text("class A: pass\nclass B(A): pass\nclass C: pass\n")
    session.reload()
    assert session.show_uml(session.scene.find_card("fs:code.py")).ok
    found = answer(session)
    assert "5 relations" in found["size"]["words"] and "group" not in found["size"]["words"] and found["parts"]["number"] == 4
