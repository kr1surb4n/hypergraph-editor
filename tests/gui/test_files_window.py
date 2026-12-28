"""What is in a file, in the real window."""


# Coloured code, bytes and a drawn SVG all reach the screen without a fault.
def test_seeing_files(shell, world):
    # The same card shows its file in several ways.
    for look in ("Preview", "Source text", "Bytes"):
        shell.choose(350, 90, look)
        wanted = {"Preview": "preview", "Source text": "text", "Bytes": "bytes"}[look]
        shell.wait_for(lambda: any(one.get("representation_id") == wanted for one in (shell.saved() or {}).get("cards", ())), look)
    (world / "a.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="5"><rect width="10" height="5" fill="#00ff00"/></svg>')
    shell.wait_for(lambda: shell.sees("New here: a.svg"), "the new file")


# The pages of a file are turned with the keys, and the slow reading does not need a touch of the mouse to appear.
def test_turning_pages_of_a_database(shell, world):
    import sqlite3

    # It is made elsewhere, so that the window sees only the finished file.
    base = sqlite3.connect(world.parent / "made.db")
    base.execute("create table people (name text)")
    base.execute("insert into people values ('Ann')")
    base.commit()
    base.close()
    (world.parent / "made.db").replace(world / "alpha.txt")

    # Give the page that is saved with the card, or 0 without a saved card.
    def part():
        card = shell.saved_card("alpha.txt")
        return (card.get("extra") or card).get("part", 1) if card else 0

    shell.choose(90, 90, "Preview")
    shell.wait_for(lambda: (shell.saved_card("alpha.txt") or {}).get("representation_id") == "preview", "the preview")
    # A key pressed before the first page is there does nothing, so press again.
    shell.wait_for(lambda: (shell.key("Next"), part() == 2)[1], "the second page")
    shell.key("Prior")
    shell.wait_for(lambda: part() == 1, "the first page again")
