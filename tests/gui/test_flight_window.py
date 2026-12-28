"""Flying in the real window: there and back, choosing, turning, and going to the canvas of a thing."""

import subprocess

from hypergraph_library import Edge, Library, Thing


# Relate the cards of the first canvas, and two files of a folder below.
def related(world):
    Library(world).change(put=[Edge("r1", "relation", "uses", ("fs:alpha.txt", "fs:beta.md")), Edge("r2", "relation", "shows", ("fs:beta.md", "fs:red.png", "fs:other"))])
    (world / "other" / "deep.txt").write_text("deep")
    things = [Thing("fs:deep.txt", "file", "deep.txt"), Thing("fs:deeper.txt", "file", "deeper.txt")]
    Library(world / "other").change(put=[Edge("r3", "relation", "below", ("fs:deep.txt", "fs:deeper.txt"))], things=things)
    (world / "other" / "deeper.txt").write_text("deeper")


# From the canvas into the picture, around in it, and to a thing in another folder.
def test_flight(shell, world):
    related(world)
    shell.wait_for(lambda: shell.sees("2 relations"), "the relations")
    shell.press("3D")
    shell.wait_for(lambda: shell.sees("6 things · 3 relations"), "the picture", 20)
    first = shell.picture()
    shell.drag((300, 300), (420, 330))
    shell.wait_for(lambda: shell.picture() != first, "another side")
    turned = shell.picture()
    # Flying goes on while a key is held.
    shell._xdo("keydown", "w")
    shell.wait_for(lambda: shell.picture() != turned, "flying")
    shell._xdo("keyup", "w")
    shell.press("Find")
    shell.type("deeper")
    shell.key("Return")
    shell.wait_for(lambda: shell.sees("deeper.txt · file · in 1 relation · in other/"), "the thing")
    shell.key("Return")
    shell.wait_for(lambda: shell.widget(text="Up one") and not shell.sees("3D ·"), "the canvas")
    shell.wait_for(lambda: shell.sees("1 selected"), "the thing on its canvas")


# Esc leads back, first from the chosen thing and then from the picture. The key leads there and back too.
def test_keys(shell, world):
    shell.key("3")
    shell.wait_for(lambda: shell.sees("No relations here"), "the empty picture", 20)
    shell.key("Escape")
    shell.wait_for(lambda: shell.sees("4 cards"), "the canvas")
    shell.key("3")
    shell.wait_for(lambda: shell.sees("3D ·"), "the picture")
    shell.key("3")
    shell.wait_for(lambda: shell.sees("4 cards"), "the canvas again")
