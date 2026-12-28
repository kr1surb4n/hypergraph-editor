"""Views in the real window: make one, leave it, and open another folder with it."""

import json
from pathlib import Path


# Read the views that are kept everywhere.
def kept(_=None):
    path = Path.home() / ".canvas" / "views.json"
    return json.loads(path.read_text())["views"] if path.exists() else []


# Choose text files as a list, save it, leave it with V, and use it again.
def test_make_and_use(shell, world):
    shell.key("v")
    shell.press("New view of what is shown…")
    shell.wait_for_editor()
    shell.type("Texts")
    shell.press("list")
    shell.wait_for(lambda: shell.sees("• list"), "the chosen form")
    shell.press("folders")
    shell.click_widget("view_names")
    shell.type("*.txt")
    shell.press("Save")
    (view,) = shell.wait_for(kept, "the view")
    assert (view["name"], view["form"], view["names"], "folder" in view["kinds"], "file" in view["kinds"]) == ("Texts", "list", "*.txt", False, True)
    shell.wait_for(lambda: shell.sees("can be used in every folder"), "the answer")
    shell.key("v")
    shell.press("Everything (leave “Texts”)")
    shell.key("c")
    shell.wait_for(lambda: shell.sees("4 cards"), "everything")
    shell.key("v")
    shell.wait_for(lambda: shell.sees("Texts: list"), "the list of views")
    shell.type("Texts")
    shell.key("Return")
    shell.wait_for(lambda: shell.sees("View “Texts” · List · 1 thing · 0 relations · 3 not in this view"), "the view")


# Try a view without saving, and remove a saved one.
def test_try_and_remove(shell):
    shell.key("v")
    shell.press("New view of what is shown…")
    shell.wait_for_editor()
    shell.press("Try")
    shell.wait_for(lambda: shell.sees("A view · 4 cards"), "the view without a name")
    assert not kept()
    shell.press("Views")
    shell.press("New view of what is shown…")
    shell.wait_for_editor()
    shell.press("Save")
    shell.wait_for(lambda: shell.sees("Give the view a name"), "the reason")
    shell.click_widget("popup_answer")
    shell.type("All")
    shell.press("Save")
    shell.wait_for(kept, "the view")
    shell.press("Views")
    shell.press("Change “All”…")
    shell.press("Remove this view")
    shell.wait_for(lambda: not kept(), "the removal")
