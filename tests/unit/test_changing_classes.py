"""Changing Python code through its class diagram."""

import pytest
from test_class_cards import CODE, classes, drawn, look, session  # noqa: F401
from workspace_shell_dpg.menu import build_context_menu, build_relation_menu, relate_command, remove_command
from workspace_shell_dpg.text_files import write_draft

# Say what the file is now.
def code(session):
    return (session.folder / "shop.py").read_text()


# Give the ids of the menu entries of a card, as seen from one of its lines.
def entries(session, card, member=None):
    menu = build_context_menu(card, session.registry, member=member)
    return {item.id: item.label for section in menu.sections for item in section.items}


# The place on a card leads to the member that stands there.
def test_member_at(session):
    card = classes(session)["Shop"]
    top = session.scene.bounds(card.placement_id)[1]
    found = [session.member_at(card, top + y) for y in range(0, int(card.h), 2)]
    assert list(dict.fromkeys(found)) == [None, "items", "sell"]


# A line is changed on the card, the code follows at once, and Ctrl+Z takes it back.
def test_change_line(session):
    card = classes(session)["Shop"]
    assert session.change_class(lambda changes, id: changes.change(id, "sell", "sell(item: Thing, n: int): bool"), card, "changed sell")
    assert "def sell(self, item: Thing, n: int) -> bool:" in code(session)
    assert "+ sell(item: Thing, n: int): bool" in drawn(session)
    assert session.undo().ok and code(session) == CODE
    assert "+ sell(item: Thing): int" in drawn(session)


# What is wrong with a typed line is said before anything is written.
def test_problem(session):
    card = classes(session)["Shop"]
    assert "bracket" in session.class_problem(lambda changes, id: changes.change(id, "sell", "sell(("), card)
    assert session.class_problem(lambda changes, id: changes.add(id, "x: int"), card) is None
    assert code(session) == CODE


# A new name goes everywhere; the card stays, there and back, wherever it was moved.
def test_rename(session):
    card = classes(session)["Thing"]
    name = session.class_names.of_class(session.class_of(card))
    uses = session.class_names.find(name)
    assert session.rename_in_code(name, "Item", [one for one in uses if one.sure])
    assert code(session) == CODE.replace("Thing", "Item")
    assert classes(session)["Item"].placement_id == card.placement_id
    for _ in range(2):
        assert session.undo().ok and classes(session)["Thing"].placement_id == card.placement_id
        assert "not in the code any more" not in " ".join(drawn(session))
        assert session.redo().ok and set(classes(session)) == {"Item", "Shop"}


# The arrow "extends" between two classes is code; other words stay on the canvas.
def test_extends(session, tmp_path):
    (tmp_path / "shop.py").write_text(CODE.replace("(Thing)", ""))
    look(session)
    cards = classes(session)
    pair = [cards["Shop"].placement_id, cards["Thing"].placement_id]
    assert session.run(relate_command(pair, "likes")).ok and code(session) == CODE.replace("(Thing)", "")
    assert session.run(relate_command(pair, "Extends")).ok and code(session) == CODE
    arrow = next(card for card in session.scene.everything() if card.label == "extends")
    assert arrow.placement_id.startswith("code:")
    menu = build_relation_menu(arrow, [(name, name) for name in arrow.ends])
    assert "stop_extending" in {item.id for section in menu.sections for item in section.items}
    # The Delete key only changes views, so it does nothing to the code.
    assert not session.run(remove_command([arrow.placement_id])).ok and "Stop extending" in session.message
    assert session.stop_extending(arrow) and code(session) == CODE.replace("(Thing)", "")
    # A circle is refused with its reason.
    session.undo()
    assert not session.run(relate_command(pair[::-1], "extends")).ok and "circle" in session.message


# New classes and members, and what goes away for good, with what still uses it.
def test_new_and_gone(session):
    card = classes(session)["Thing"]
    assert session.change_class(lambda changes, id: changes.new_class("shop.py", "Big", id), card, "made Big")
    assert "class Big(Thing):\n    pass\n" in code(session) and set(classes(session)) == {"Thing", "Shop", "Big"}
    edit, lines = session.plan_deleting(card, "name")
    assert "name: str" in code(session) and not lines
    edit, lines = session.plan_deleting(card, None)
    assert [one.partition(" · ")[2].partition(" · ")[0] for one in lines] == ["line 7", "line 8", "line 10", "line 14"]
    assert session.do_in_code(edit, "deleted Thing") and "class Thing" not in code(session)


# Words that were typed into the file and not saved must not be lost.
def test_unsaved_words(session, tmp_path):
    editor = session.open_text(session.scene.find_card("fs:shop.py"))
    write_draft(tmp_path, editor.draft_path, "class Mine: pass\n")
    card = classes(session)["Shop"]
    assert not session.change_class(lambda changes, id: changes.add(id, "x: int"), card, "added x")
    assert "unsaved" in session.message and code(session) == CODE


# The menu speaks of the line under the pointer.
def test_menu(session):
    card = classes(session)["Shop"]
    found = entries(session, card, "sell")
    assert {"change_member", "rename_member", "delete_member", "rename_class", "add_attribute", "add_method", "new_class", "new_subclass", "delete_class"} <= set(found)
    assert "sell" in found["change_member"] and "change_member" not in entries(session, card)
