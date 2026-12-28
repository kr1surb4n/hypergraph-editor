"""Kinds of arrows in the real window: choose a look, see it, change it, take it away."""

import json

ALPHA, BETA = (70, 70), (290, 70)


# Read the kinds that the library of the folder holds.
def kinds(folder):
    path = folder / ".canvas" / "hypergraph.json"
    return json.loads(path.read_text()).get("kinds", []) if path.exists() else []


# Give the place of the word on the only relation, in canvas units.
def word_place(shell):
    (relation,) = shell.wait_for(lambda: (shell.saved() or {}).get("relations"), "the relation")
    # Its place counts from the middle of the gap between the two cards.
    return (240 + relation["x"], 90 + relation["y"])


# Relate two cards, and describe the kind from the menu of the arrow.
def test_from_the_arrow(shell, world):
    shell.click(*ALPHA)
    shell._xdo("keydown", "ctrl")
    shell.click(*BETA)
    shell._xdo("keyup", "ctrl")
    shell.key("r")
    shell.wait_for_editor()
    shell.type("part of")
    shell.key("Return")
    place = word_place(shell)
    shell.choose(*place, "Kind of arrow…")
    shell.wait_for_editor()
    shell.press("dashed")
    shell.wait_for(lambda: shell.sees("• dashed"), "the chosen line")
    shell.press("diamond")
    shell.press("blue")
    shell.press("Save")
    (kind,) = shell.wait_for(lambda: kinds(world), "the kind")
    assert (kind["word"], kind["line"], kind["head"], kind["color"]) == ("part of", "dashed", "diamond", "#68a0f0")
    shell.wait_for(lambda: shell.sees("look like this in “world” and below"), "the answer")
    shell.choose(*place, "Kind of arrow…")
    shell.press("Remove this kind")
    shell.wait_for(lambda: not kinds(world), "the removal")
    shell.key("ctrl+z")
    shell.wait_for(lambda: kinds(world), "the undo")


# From the empty canvas: a mistake is said in the dialog, and a filter gets its line by itself.
def test_from_the_list(shell, world):
    shell.choose(600, 400, "Kinds of arrows…")
    shell.press("New kind…")
    shell.wait_for_editor()
    shell.press("Save")
    shell.wait_for(lambda: shell.sees("Give the word"), "the reason")
    shell.click_widget("popup_answer")
    shell.type("sorted")
    shell.click_widget("kind_filter")
    shell.type("sort -u")
    shell.press("Save")
    (kind,) = shell.wait_for(lambda: kinds(world), "the kind")
    assert kind["word"] == "sorted" and kind["filter"] == "| sort -u"
    shell.choose(600, 400, "Kinds of arrows…")
    shell.wait_for(lambda: shell.sees("sorted: solid · filled head · | sort -u"), "the list")
