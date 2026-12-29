"""New files made in the real window."""


# Make a file by its name, write into it, and save.
def test_new_file(shell, world):
    shell.choose(500, 400, "New text file…")
    shell.wait_for_editor()
    shell.type("fresh.txt")
    shell.key("Return")
    shell.wait_for(lambda: (world / "fresh.txt").exists(), "the file on the disk")
    shell.wait_for(lambda: shell.sees("Save"), "the editor")
    shell.type("hello")
    shell.key("ctrl+s")
    shell.wait_for(lambda: (world / "fresh.txt").read_text().strip() == "hello", "the words in the file")


# Turn a note into a file with the name that is suggested.
def test_note_to_file(shell, world):
    shell.choose(500, 400, "Add note")
    shell.wait_for(lambda: any(card.get("kind") == "note" for card in (shell.saved() or {}).get("cards", [])), "the note")
    shell.key("Escape")
    shell.choose(520, 420, "Turn into a text file…")
    shell.wait_for_editor()
    shell.key("ctrl+a")
    shell.type("mine.md")
    shell.key("Return")
    shell.wait_for(lambda: (world / "mine.md").exists(), "the file on the disk")
