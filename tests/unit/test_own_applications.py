"""What other applications write into a folder can be seen in the editor."""

import pytest
from hypergraph_library import Hypergraph
from workspace_shell_dpg.analysing import whole_from
from workspace_shell_dpg.menu import add_note_command, build_canvas_menu, remove_command
from workspace_shell_dpg.scene import WRITTEN
from workspace_shell_dpg.session import CanvasSession


# A folder with a file, and an application that has written about it and about things of its own.
@pytest.fixture
def graph(tmp_path):
    (tmp_path / "plan.md").write_text("plan")
    graph = Hypergraph(tmp_path)
    graph.join("Paint", "waits for", "Buy paint")
    graph.join("Paint", "is in", "plan.md")
    return graph


# They are counted, and come onto the canvas as notes with their relations. Undo takes them away again, but not from the library.
def test_show_them(graph, tmp_path):
    session = CanvasSession(tmp_path)
    assert [thing.name for thing in session.without_card] == ["Buy paint", "Paint"]
    assert session.show_things().ok
    notes = {card.note_text: card for card in session.scene.cards if card.kind == "note"}
    assert set(notes) == {"Buy paint", "Paint"} and session.without_card == []
    shown = [placed.card.label for placed in session.scene.layout() if placed.card.ends is not None]
    assert sorted(shown) == ["is in", "waits for"]
    # None lies on another, and the subject stands on the left.
    boxes = [(placed.x, placed.y, placed.w, placed.h) for placed in session.scene.layout() if placed.card.ends is None]
    assert not any(a is not b and a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3] for a in boxes for b in boxes)
    assert notes["Paint"].x < notes["Buy paint"].x
    session.flush()
    # The application goes on with the same things.
    assert graph.find(about="Paint", word="waits for")[0].names == ("Paint", "Buy paint")
    session.undo()
    session.flush()
    assert len(graph.find()) == 2 and len(session.without_card) == 2
    session.close()


# What comes later is noticed while the window is open.
def test_later(graph, tmp_path):
    now = [1e9]
    session = CanvasSession(tmp_path, clock=lambda: now[0])
    session.show_things()
    session.flush()
    graph.join("Buy paint", "waits for", "Get money")
    for _ in range(3):
        now[0] += 5
        session.watch()
    assert [thing.name for thing in session.without_card] == ["Get money"]
    session.show_things()
    assert len([card for card in session.scene.cards if card.kind == "note"]) == 3
    session.close()


# The analysis and the 3D picture know them without any card.
def test_whole(graph, tmp_path):
    session = CanvasSession(tmp_path)
    whole = whole_from(session.folder, session.scene)
    assert sorted(whole.name_of(end) for edge in whole.edges.values() if edge.label == "waits for" for end in edge.ends) == ["Buy paint", "Paint"]
    session.close()


# The menu offers it only when there is something to show.
def test_menu():
    # List the entries of a menu.
    def entries(**more):
        return {item.id: item.label for section in build_canvas_menu(0, 0, **more).sections for item in section.items}

    assert "show_things" not in entries() and entries(without_card=2)["show_things"] == "Show what programs wrote here (2)"


# Nothing to show says so.
def test_nothing(tmp_path):
    session = CanvasSession(tmp_path)
    assert session.without_card == [] and not session.show_things().ok and session.message
    session.close()


# A card is only a view of such a thing: whatever is done with it, the application keeps what it wrote.
def test_nothing_is_lost(graph, tmp_path):
    graph.group("Today", ["Paint", "Buy paint"])
    before = sorted(map(str, graph.find()))
    session = CanvasSession(tmp_path)

    # Save, and look at what the application finds.
    def kept():
        session.flush()
        return sorted(map(str, graph.find())) == before and graph.groups() == {"Today": ["Buy paint", "Paint"]}

    assert session.run(add_note_command(0, 0, placement_id="own")).ok and kept()
    session.show_things()
    assert kept()
    names = [card.placement_id for card in session.scene.cards if card.extra.get(WRITTEN)]
    assert len(names) == 2
    for name in names:
        assert session.run(remove_command([name])).ok and kept()
    assert len(session.without_card) == 2
    for step in (session.undo, session.undo, session.undo, session.redo, session.redo):
        assert step().ok and kept()
    session.reload()
    assert kept()
    session.close()


# A relation that somebody takes out by hand is taken out, also when it was written by a program.
def test_take_out_by_hand(graph, tmp_path):
    session = CanvasSession(tmp_path)
    session.show_things()
    session.run(remove_command([next(card.placement_id for card in session.scene.cards if card.label == "waits for")]))
    session.flush()
    assert [one.word for one in graph.find()] == ["is in"]
    session.close()
