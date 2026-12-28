"""What stands out among the relations, in the real window: asked from the menu, followed with a click."""

from hypergraph_library import Edge, Library


# The answer opens by itself, a sentence leads to its thing, and all of them can stay as a note.
def test_analysis(shell, world):
    ends = [("fs:alpha.txt", "fs:beta.md"), ("fs:beta.md", "fs:red.png"), ("fs:beta.md", "fs:other")]
    Library(world).change(put=[Edge(f"relation:{number}", "relation", f"word {number}", pair) for number, pair in enumerate(ends)])
    shell.press("Reload")
    shell.wait_for(lambda: shell.sees("3 relations"), "the relations")
    shell.choose(60, 500, "Analyse the relations…")
    shell.wait_for(lambda: shell.sees("What stands out"), "the findings", 40)
    assert shell.sees("4 things are joined by 3 relations.")
    shell.press(next(one["text"] for one in shell.widgets() if one["text"].startswith("“beta.md” holds the most together")))
    shell.wait_for(lambda: shell.sees("1 selected") or shell.sees("findings"), "the thing")
    shell.choose(60, 500, "What the analysis found…")
    shell.press("Keep it as a note")
    shell.wait_for(lambda: any("holds the most together" in (card.get("note_text") or "") for card in (shell.saved() or {}).get("cards", [])), "the note")
