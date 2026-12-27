"""Watching the disk in the real window, without touching the window at all."""


# A new picture appears by itself, and leaves by itself.
def test_files_come_and_go(shell, world):
    (world / "zebra.txt").write_text("hello")
    shell.wait_for(lambda: shell.sees("zebra.txt"), "the news")
    shell.wait_for(lambda: shell.sees("New here"), "the announcement")
    (world / "zebra.txt").unlink()
    shell.wait_for(lambda: shell.sees("Gone"), "the farewell")
