"""Which entries the menus offer for which card."""

from workspace_shell_dpg.menu import build_canvas_menu, build_context_menu
from workspace_shell_dpg.representation_defaults import default_registry
from workspace_shell_dpg.scene import SceneCard


# Build a card of one kind.
def card(kind, name="x", **more):
    path = {"source_path": name} if kind in ("file", "folder") else {}
    return SceneCard(name, 10, 20, 160, 80, label=name, kind=kind, **path, **more)


# Map each entry's words to its entry, sub-entries included.
def entries(menu):
    return {sub.label: sub for item in menu.items for sub in (item, *item.items)}


# Build the menu of one card.
def menu_of(target, **more):
    return entries(build_context_menu(target, default_registry(), **more))


# A file can be hidden but never removed.
def test_file_menu_hides_but_never_removes():
    menu = menu_of(card("file"))
    assert menu["Hide"].action.build_command().payload == {"placement_ids": ["x"], "hidden": True}
    assert not any("Remove" in words for words in menu)


# A folder can be entered, or opened beside itself as a portal.
def test_folder_menu_enters_and_opens_a_portal():
    menu = menu_of(card("folder", "docs"))
    assert menu["Enter"].action.build_command().name == "enter_card"
    command = menu["Open as portal"].action.build_command()
    assert command.name == "add_portal"
    assert command.payload["portal"]["target"] == {"path": "docs", "kind": "folder_canvas"}
    assert command.payload["portal"]["view_state"]["projection"]["open"] is True
    assert (command.payload["x"], command.payload["label"]) == (10 + 160 + 40, "docs")


# Notes and portals can be removed.
def test_canvas_objects_can_be_removed():
    for kind in ("note", "portal"):
        assert menu_of(card(kind))["Remove from canvas"].action.build_command().name == "remove_placements"


# A group folds, unfolds, gets a name and comes apart.
def test_group_menu():
    group = card("group", members=("a", "b"))
    menu = menu_of(group)
    assert menu["Fold up"].action.build_command().payload == {"placement_id": "x", "collapsed": True}
    assert menu["Ungroup"].action.build_command().name == "ungroup"
    assert menu["Rename…"].action.build_command().name == "rename"
    group.collapsed = True
    assert "Unfold" in menu_of(group)


# With several cards chosen the menu acts on all of them.
def test_selection_menu():
    menu = menu_of(card("note"), selected=["x", "y", "z"])
    assert menu["Group 3 cards"].action.build_command().payload["placement_ids"] == ["x", "y", "z"]
    assert menu["Hide 3 cards"].action.build_command().payload["placement_ids"] == ["x", "y", "z"]
    assert "Group 1 cards" not in menu_of(card("note"), selected=["x"])


# The canvas menu offers hidden cards only when there are some.
def test_canvas_menu_shows_hidden_cards():
    assert not any("hidden" in words for words in entries(build_canvas_menu(0, 0)))
    menu = entries(build_canvas_menu(0, 0, hidden_ids=["a", "b"]))
    assert menu["Show 2 hidden"].action.build_command().payload == {"placement_ids": ["a", "b"], "hidden": False}


# Portals and groups have one look, so they do not offer a choice of looks.
def test_no_choice_of_looks_when_there_is_only_one():
    assert "Represent as..." not in menu_of(card("portal"))
    assert "Represent as..." in menu_of(card("file"))
