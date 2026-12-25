"""Links in the real window: bring something here, keep it safe, edit it on purpose, copy it."""

import json

import pytest


# Give the other folder a note, so there is something to link and edit.
@pytest.fixture
def world(world):
    sidecar = world / "other" / ".canvas"
    sidecar.mkdir()
    note = {"placement_id": "idea", "x": 50, "y": 200, "w": 200, "h": 100, "label": "Idea", "kind": "note"}
    note |= {"representation_id": "virtual_note", "note_text": "first idea"}
    (sidecar / "shell_canvas.json").write_text(json.dumps({"version": 4, "cards": [note]}))
    return world


# Read the words of the original note from the disk.
def original(shell):
    return shell.saved(shell.folder / "other")["cards"][0]["note_text"]


# Open the other folder as a portal, use its note here, and give back where the link landed.
@pytest.fixture
def link(shell):
    shell.choose(70, 190, "Open as portal")
    portal = shell.wait_for(lambda: (shell.saved() or {}).get("portals"), "the portal")[0]
    # The portal opens at zoom 0.6; aim at the middle of the note inside it.
    shell.choose(portal["x"] + 8 + 150 * 0.6, portal["y"] + 28 + 250 * 0.6, "Use on this canvas")
    record = shell.wait_for(lambda: shell.saved()["proxies"], "the link")[0]
    # The link lands beside the portal; bring it to a free place on screen.
    shell.key("Home")
    return record


# A thing seen in a portal becomes a link to the original.
def test_use_here_makes_a_link(shell, link):
    assert link["target"] == {"canvas": "other", "element": "idea"}
    assert link["mutability"] == "read_only_linked"


# The whole road: refused, allowed, edited at the source, undone at the source.
def test_edit_the_original_on_purpose(shell, link):
    spot = shell.on_screen(link)
    shell.double_click(*spot)
    shell.wait_for(lambda: shell.sees("read-only"), "the refusal")
    shell.choose(*spot, "Allow editing the original")
    shell.wait_for(lambda: shell.saved()["proxies"][0]["mutability"] == "read_write_linked", "the permission")
    shell.double_click(*spot)
    shell.wait_for(lambda: shell.widget(text="Save"), "the editor")
    shell.key("ctrl+a")
    shell.type("better idea")
    shell.press("Save")
    shell.wait_for(lambda: original(shell) == "better idea", "the change at the source")
    shell.key("ctrl+z")
    shell.wait_for(lambda: original(shell) == "first idea", "the undo at the source")


# A real copy is an ordinary note that remembers its origin.
def test_real_copy(shell, link):
    shell.choose(*shell.on_screen(link), "Make a real copy")
    notes = lambda: [card for card in shell.saved()["cards"] if card["kind"] == "note"]
    copy = shell.wait_for(notes, "the copy")[0]
    assert (copy["note_text"], copy["origin"]) == ("first idea", {"canvas": "other", "element": "idea"})


# The link leads back to where the original lives.
def test_go_to_the_source(shell, link):
    shell.choose(*shell.on_screen(link), "Go to the source")
    shell.wait_for(lambda: shell.widget(text=">"), "the trail")
    shell.wait_for(lambda: shell.sees("1 selected"), "the original")
