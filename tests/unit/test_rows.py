"""The list and the table: the cards of a canvas as rows."""

import os

import pytest

from workspace_shell_dpg.drawing import Head, Words, draw_canvas
from workspace_shell_dpg.interaction import LEFT, RIGHT, CanvasInput
from workspace_shell_dpg.menu import (
    add_link_command,
    add_note_command,
    build_canvas_menu,
    build_context_menu,
    collapse_command,
    group_command,
    hide_command,
    level_command,
    move_command,
    relate_command,
    remove_command,
)
from workspace_shell_dpg.rows import HEADER_H, ROW_H, spans
from workspace_shell_dpg.windows import command_for

A, SUB = "fs:a.txt", "fs:sub"


# Two notes, one of them grouped with the file, and a relation.
@pytest.fixture
def filled(session):
    session.run(add_note_command(1000, 0, placement_id="n10", note_text="Item 10\nmore words"))
    session.run(add_note_command(1000, 300, placement_id="n9", note_text="item 9"))
    session.run(group_command([A, "n9"], group_id="g", label="Garden"))
    session.run(relate_command(["n10", A], "explains"))
    session.settle(1000, 640)
    return session


# Name the rows from top to bottom; relations are called by their word.
def rows(session):
    return [placed.card.label if placed.card.ends else placed.card.placement_id for placed in session.scene.layout()]


# Give the middle of a row on screen.
def middle(session, name):
    return 300, HEADER_H + rows(session).index(name) * ROW_H + ROW_H / 2 + session.camera.pan_y


# Click a row or a place.
def click(session, name, **keys):
    pointer = CanvasInput(session)
    place = middle(session, name) if isinstance(name, str) else name
    pointer.press(LEFT, *place, **keys)
    pointer.release(LEFT, *place)


# Give everything that is written on the screen.
def written(session, width=1000, height=640):
    return [shape.text for shape in draw_canvas(session, width, height) if isinstance(shape, Words)]


# Click the title of a column.
def sort(session, column):
    left = next(left for key, _title, left, _wide in spans("table", session.view[0]) if key == column)
    click(session, (left + 5, 5))


# The list goes from groups to relations, by name, and numbers count as numbers in the table.
def test_the_order(filled):
    filled.set_perspective("list")
    assert rows(filled) == ["g", A, "n9", SUB, "n10", "explains"]
    filled.set_perspective("table")
    assert rows(filled) == [A, "explains", "g", "n9", "n10", SUB]


# Folding does not matter, hiding does, and the window of a group lists only the group.
def test_what_is_listed(filled):
    filled.run(collapse_command("g", True))
    filled.run(hide_command([SUB]))
    filled.set_perspective("list")
    assert rows(filled) == ["g", A, "n9", "n10", "explains"]
    filled.enter_group("g")
    assert rows(filled) == [A, "n9"]


# A click on a title sorts, a second one turns it round, and empty cells stay at the end.
def test_sorting(filled, world):
    (world / "big.bin").write_bytes(b"x" * 5000)
    os.utime(world / "big.bin", (1, 1))
    filled.reload()
    filled.set_perspective("table")
    sort(filled, "size")
    assert rows(filled)[:2] == [A, "fs:big.bin"]
    sort(filled, "size")
    assert rows(filled)[:2] == ["fs:big.bin", A]
    sort(filled, "changed")
    assert rows(filled)[0] == "fs:big.bin"
    sort(filled, "relations")
    sort(filled, "relations")
    assert set(rows(filled)[:2]) == {A, "n10"}
    assert filled.scene.selected_ids() == []


# The cells say what is known, also about linked files.
def test_the_cells(filled, world):
    inner = filled.canvas_of(world / "sub").card_by_id("fs:inner.txt")
    filled.run(add_link_command(inner, "sub", "fs:inner.txt", 0, 900))
    filled.set_perspective("table")
    texts = written(filled)
    for words in ("Name", "In group", "Garden", "Item 10 more words", "5 B", "11 B", "Text, linked"):
        assert words in texts, words
    # A short note is not repeated beside its own name, and a date is never cut.
    assert texts.count("item 9") == 1 and not any(text.startswith("20") and "…" in text for text in texts)
    assert any("Item 10 — explains → a.txt" in text for text in texts)
    assert sum(isinstance(shape, Head) for shape in draw_canvas(filled, 1000, 640)) == 1


# A file that grows shows its new size without a reload.
def test_sizes_follow_the_disk(filled, world):
    filled.set_perspective("table")
    (world / "a.txt").write_text("x" * 700)
    filled.clock.now += 1
    assert filled.watch() and "700 B" in written(filled)


# Click, Ctrl+click and Shift+click choose rows, and nothing can be dragged.
def test_choosing(filled):
    filled.set_perspective("list")
    click(filled, "g")
    click(filled, "n9", band=True)
    assert filled.scene.selected_ids() == ["g", A, "n9"]
    click(filled, A, adding=True)
    assert filled.scene.selected_ids() == ["g", "n9"]
    click(filled, SUB)
    assert filled.scene.selected_ids() == [SUB]
    before = filled.scene.card_by_id(SUB).x
    pointer = CanvasInput(filled)
    pointer.press(LEFT, *middle(filled, SUB))
    pointer.move(400, 500)
    pointer.release(LEFT, 400, 500)
    assert filled.scene.card_by_id(SUB).x == before
    filled.step(1)
    assert filled.scene.selected_ids() == ["n10"]
    filled.step(-9)
    assert filled.scene.selected_ids() == ["g"]


# The rows scroll between the first and the last, and a searched card comes into view.
def test_scrolling(filled):
    for number in range(60):
        filled.run(add_note_command(0, 2000 + 200 * number, placement_id=f"x{number}", note_text=f"zebra {number}"))
    filled.set_perspective("list")
    pointer = CanvasInput(filled)
    pointer.wheel(300, 300, up=True)
    assert filled.camera.pan_y == 0
    for _turn in range(100):
        pointer.wheel(300, 300, up=False)
    lowest = 640 - HEADER_H - len(rows(filled)) * ROW_H
    assert filled.camera.pan_y == lowest and (filled.camera.zoom, filled.camera.pan_x) == (1, 0)
    assert "zebra 59" in written(filled) and "Name" in written(filled) and "Garden" not in written(filled)
    filled.jump_to("x5", 1000, 640)
    assert 0 < middle(filled, "x5")[1] < 640 and filled.scene.selected_ids() == ["x5"]
    # When most rows go, no empty screen stays behind.
    filled.run(remove_command([f"x{number}" for number in range(60)]))
    filled.settle(1000, 640)
    assert filled.camera.pan_y == 0
    filled.set_perspective("canvas")
    assert filled.camera.zoom == 1


# What works on rows is saved like on the canvas; what makes no sense there is refused with a reason.
def test_working_in_the_list(filled):
    filled.set_perspective("list")
    for command in (move_command([SUB], 5, 5), level_command([SUB], 1), collapse_command("g", True)):
        assert not filled.run(command).ok and "canvas" in filled.message
    place = filled.room_below()
    assert filled.run(add_note_command(*place, placement_id="new", note_text="new")).ok
    assert filled.run(group_command([SUB, "n10"], group_id="h")).ok
    assert "new" in rows(filled) and "h" in rows(filled)
    filled.set_perspective("canvas")
    new = filled.scene.bounds("new")
    others = [placed for placed in filled.scene.layout() if placed.card.placement_id != "new"]
    assert all(placed.y + placed.h <= new[1] for placed in others)


# Double-click enters a group, edits a note, and does nothing on the titles.
def test_double_click(filled):
    filled.set_perspective("list")
    pointer = CanvasInput(filled)
    assert pointer.double_click(300, 5) is None
    assert pointer.double_click(*middle(filled, "n10")).kind == "edit_note"
    pointer.double_click(*middle(filled, "g"))
    assert rows(filled) == [A, "n9"] and not filled.scene.card_by_id("g").collapsed


# Every perspective leads to the three others, here and in a new window; the card menu leaves out what is refused.
def test_menus_and_command(filled, world):
    for shown in ("canvas", "graph", "list", "table"):
        labels = " ".join(item.label for part in build_canvas_menu(0, 0, perspective=shown).sections for item in part.items)
        for other in ("canvas", "graph", "list", "table"):
            assert (f"Show the {other}" in labels) == (other != shown) == (f"{other.capitalize()} in a new window" in labels)
        assert ("Add note" in labels) == (shown != "graph")
    menu = build_context_menu(filled.scene.card_by_id("g"), filled.registry, selected=["g", "n10"], perspective="list")
    ids = {item.id for part in menu.sections for item in part.items}
    assert "level" not in ids and "collapse" not in ids and {"ungroup", "group", "enter_card"} <= ids
    assert "--table" in command_for(world, "table") and "--list" in command_for(world, "list")
    filled.set_perspective("list")
    assert CanvasInput(filled).press(RIGHT, *middle(filled, "g")).kind == "card_menu"
    assert CanvasInput(filled).press(RIGHT, 300, 630).kind == "canvas_menu"


# A relation row is chosen and removed like any other, and an empty canvas is no problem.
def test_removing_everything(filled):
    filled.set_perspective("table")
    click(filled, "explains")
    filled.run(remove_command(filled.scene.selected_ids()))
    assert "explains" not in rows(filled)
    filled.run(remove_command(["n10", "n9", "g"]))
    filled.run(hide_command([A, SUB]))
    assert rows(filled) == [] and written(filled)
    filled.step(1)
