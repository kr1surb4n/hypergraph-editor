"""Class diagrams on the canvas that follow the code."""

import pytest
from workspace_shell_dpg.drawing import Head, Words, draw_canvas
from workspace_shell_dpg.menu import build_context_menu, move_command, remove_command, show_classes_command
from workspace_shell_dpg.session import CanvasSession

CODE = """class Thing:
    name: str

    def open(self): ...


class Shop(Thing):
    items: list[Thing]

    def sell(self, item: Thing) -> int:
        return 1
"""


# Open a folder with two classes and their diagram.
@pytest.fixture
def session(tmp_path):
    (tmp_path / "shop.py").write_text(CODE)
    session = CanvasSession(tmp_path)
    assert session.show_uml(session.scene.find_card("fs:shop.py")).ok
    yield session
    session.close()


# Let time pass, so that the session looks at the files again.
def look(session, now=[1e9]):
    now[0] += 10
    session.clock = lambda now=now[0]: now
    return session.watch()


# Give the class cards by the names of their classes.
def classes(session):
    return {card.label: card for card in session.scene.cards if card.kind == "class"}


# Read the words drawn on the canvas.
def drawn(session):
    return [op.text for op in draw_canvas(session, 2000, 1600) if isinstance(op, Words)]


# Every class is a card in one group, with its members and arrows, and none covers another.
def test_diagram(session):
    cards = classes(session)
    assert set(cards) == {"Thing", "Shop"}
    group = next(card for card in session.scene.cards if card.members is not None)
    assert set(group.members) == {card.placement_id for card in cards.values()}
    words = drawn(session)
    assert {"+ name: str", "+ open()", "+ items: list[Thing]", "+ sell(item: Thing): int"} <= set(words)
    arrows = {card.label: card for card in session.scene.everything() if card.ends is not None}
    assert set(arrows) == {"extends", "items"}
    assert arrows["extends"].ends == (cards["Shop"].placement_id, cards["Thing"].placement_id)
    assert arrows["extends"].arrow.head == "hollow"
    boxes = [session.scene.bounds(card.placement_id) for card in cards.values()]
    assert boxes[0][0] + boxes[0][2] <= boxes[1][0] or boxes[1][0] + boxes[1][2] <= boxes[0][0]


# The diagram changes when the code does, and undo of the user's steps still works.
def test_following(session, tmp_path):
    cards = classes(session)
    thing = cards["Thing"]
    session.run(move_command([thing.placement_id], 5, 5))
    at = (thing.x, thing.y)
    (tmp_path / "shop.py").write_text(CODE.replace("Thing", "Item").replace("    name: str\n", "    name: str\n    size: int\n") + "\n\nclass Third: pass\n")
    assert look(session)
    cards = classes(session)
    assert set(cards) == {"Item", "Shop", "Third"} and cards["Item"].placement_id == thing.placement_id
    assert "+ size: int" in drawn(session)
    group = next(card for card in session.scene.cards if card.members is not None)
    assert cards["Third"].placement_id in group.members
    assert session.undo().ok and (cards["Item"].x, cards["Item"].y) == (at[0] - 5, at[1] - 5)
    assert not look(session)


# A class that is gone says so; one that was taken away stays away, until all are wanted again.
def test_gone_and_taken_away(session, tmp_path):
    cards = classes(session)
    assert session.run(remove_command([cards["Shop"].placement_id])).ok
    (tmp_path / "shop.py").write_text(CODE + "\n\nclass Third: pass\n")
    look(session)
    assert set(classes(session)) == {"Thing", "Third"} and "class Shop" in (tmp_path / "shop.py").read_text()
    (tmp_path / "shop.py").write_text(CODE)
    look(session)
    assert "not in the code any more" in " ".join(drawn(session))
    group = next(card for card in session.scene.cards if card.members is not None)
    entries = {item.id: item for section in build_context_menu(group, session.registry).sections for item in section.items}
    assert session.run(entries["show_classes"].action.build_command()).ok
    look(session)
    assert "Shop" in classes(session)


# The diagram is there again when the canvas is opened again, with what the code says now.
def test_kept(session, tmp_path):
    session.flush()
    (tmp_path / "shop.py").write_text(CODE.replace("sell", "buy"))
    again = CanvasSession(tmp_path)
    assert set(classes(again)) == {"Thing", "Shop"} and "+ buy(item: Thing): int" in drawn(again)
    assert len([card for card in again.scene.everything() if card.ends is not None]) == 2
    again.close()


# A double-click opens the code of the class alone.
def test_edit(session, tmp_path):
    file = session.open_class(classes(session)["Shop"])
    assert file.text.startswith("class Shop(Thing):") and file.text.rstrip().endswith("return 1")


# The arrows belong to the code. Files with too many or no classes say so.
def test_refused(session, tmp_path):
    arrow = next(card for card in session.scene.everything() if card.label == "extends")
    assert not session.run(remove_command([arrow.placement_id])).ok and "shop.py" in session.message
    (tmp_path / "empty.py").write_text("x = 1\n")
    session.reload()
    assert not session.show_uml(session.scene.find_card("fs:empty.py")).ok and "no classes" in session.message
    assert show_classes_command("g").name == "show_classes"


# Heads of arrows are drawn hollow where a class is extended.
def test_heads(session):
    assert any(isinstance(op, Head) for op in draw_canvas(session, 2000, 1600))


# Far away, the names of the classes can still be read, and an arrow says only its own word.
def test_far_away(session):
    session.camera.zoom = 0.25
    words = [op for op in draw_canvas(session, 2000, 1600) if isinstance(op, Words)]
    name = next(op for op in words if op.text == "Shop")
    assert name.size >= 8.0
    assert not any("from shop.py" in op.text for op in words)


# After a step back the diagram still says what the code says now.
def test_undo_after_a_change(session, tmp_path):
    session.run(move_command([classes(session)["Thing"].placement_id], 5, 5))
    (tmp_path / "shop.py").write_text(CODE.replace("Shop", "Market") + "\n\nclass Third: pass\n")
    look(session)
    # Back before the diagram, and forward again: the remembered cards are older than the code.
    assert session.undo().ok and session.undo().ok and not classes(session)
    assert session.redo().ok
    assert set(classes(session)) == {"Thing", "Market", "Third"}


# Without a diagram nobody has to look at the code again and again.
def test_no_diagram_no_news(session, tmp_path):
    session.undo()
    (tmp_path / "shop.py").write_text("class Other: pass\n")
    look(session)
    assert not session._watch_classes()


# Drawing between a change and the next look does not hide the change, and does not look at the disk itself.
def test_drawing_does_not_hide_a_change(session, tmp_path, monkeypatch):
    (tmp_path / "shop.py").write_text(CODE + "\n\nclass Third: pass\n")
    with monkeypatch.context() as patch:
        patch.setattr("hypergraph_library.python_classes._stamp", lambda path: pytest.fail("looked at the disk"))
        drawn(session)
    session._show_inherited()
    look(session)
    assert "Third" in classes(session)
