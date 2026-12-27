"""Real files in the real window: locked first, then on purpose, then back again."""


# The whole road to the trash: unlock, ask, confirm, undo.
def test_trash_on_purpose(shell, world, own_trash):
    # alpha.txt is the first card on the grid.
    shell.click(70, 70, button=3)
    shell.wait_for(lambda: shell.widget(text="Unlock for changes"), "the locked menu")
    assert shell.widget(text="Move to trash…") is None
    shell.press("Unlock for changes")
    shell.choose(70, 70, "Move to trash…")
    shell.wait_for(lambda: shell.sees("alpha.txt"), "the question")
    shell.press("Cancel")
    assert (world / "alpha.txt").exists()
    shell.choose(70, 70, "Move to trash…")
    shell.press("Move to trash")
    shell.wait_for(lambda: not (world / "alpha.txt").exists(), "the file to go")
    assert (own_trash / "files" / "alpha.txt").exists()
    shell.key("ctrl+z")
    shell.wait_for(lambda: (world / "alpha.txt").exists(), "the file to come back")


# A new name is typed over the old one and lands on the disk.
def test_rename_on_disk(shell, world):
    shell.choose(70, 70, "Unlock for changes")
    shell.choose(70, 70, "Rename on disk…")
    shell.wait_for_editor()
    shell.key("ctrl+a")
    shell.type("omega.txt")
    shell.key("Return")
    shell.wait_for(lambda: (world / "omega.txt").exists(), "the new name")
    assert not (world / "alpha.txt").exists()


# A folder of this canvas is one click away when moving.
def test_move_to_a_folder(shell, world):
    shell.choose(70, 70, "Unlock for changes")
    shell.choose(70, 70, "Move to folder…")
    shell.press("other")
    shell.wait_for(lambda: (world / "other" / "alpha.txt").exists(), "the move")
