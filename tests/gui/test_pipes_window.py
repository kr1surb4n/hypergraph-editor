"""Pipes in the real window."""


# Put a command on the canvas and wait until it is saved.
def add(shell, x, y, words, count):
    shell.choose(x, y, "Add command…")
    shell.wait_for_editor()
    shell.type(words)
    shell.key("Return")
    shell.wait_for(lambda: sum(one["kind"] == "command" for one in (shell.saved() or {}).get("cards", ())) == count, "the command")


# Connect two commands with a pipe and run them from the second one.
def test_draw_and_run(shell, world):
    add(shell, 40, 280, "echo hello", 1)
    add(shell, 480, 280, "tr a-z A-Z > got", 2)
    shell.click(100, 380)
    shell._xdo("keydown", "ctrl")
    shell.click(560, 380)
    shell._xdo("keyup", "ctrl")
    shell.key("r")
    shell.wait_for_editor()
    # The toolbar shows such a sign too, so type it instead of clicking the suggestion.
    shell.type("|")
    shell.key("Return")
    shell.wait_for(lambda: (shell.saved() or {}).get("relations"), "the pipe")
    shell.choose(560, 380, "Run 2 connected cards")
    shell.wait_for(lambda: (world / "got").exists() and (world / "got").read_text() == "HELLO\n", "what came through the pipe")


# Send a file through a filter, started from the menu of the arrow.
def test_a_file_through_a_filter(shell, world):
    add(shell, 660, 260, "cat > got", 1)
    # The middle of alpha.txt, then the middle of the command.
    shell.click(130, 90)
    shell._xdo("keydown", "ctrl")
    shell.click(810, 325)
    shell._xdo("keyup", "ctrl")
    shell.key("r")
    shell.wait_for_editor()
    shell.type("| tr a-z A-Z")
    shell.key("Return")
    shell.wait_for(lambda: (shell.saved() or {}).get("relations"), "the pipe")
    # The word stands in the middle between them, beside the other cards.
    shell.choose(475, 195, "Run 2 connected cards")
    shell.wait_for(lambda: (world / "got").exists() and (world / "got").read_text() == "ALPHA TEXT\n", "what came through the filter")


# A flow without end shows what passes, is counted in the status line, and stops from an empty place.
def test_an_endless_flow(shell, world):
    add(shell, 660, 260, "while sleep 0.1; do echo tick; done", 1)
    add(shell, 40, 480, "cat > got", 2)
    shell.click(810, 325)
    shell._xdo("keydown", "ctrl")
    shell.click(190, 545)
    shell._xdo("keyup", "ctrl")
    shell.key("r")
    shell.wait_for_editor()
    shell.type("|")
    shell.key("Return")
    shell.wait_for(lambda: (shell.saved() or {}).get("relations"), "the pipe")
    shell.choose(810, 325, "Run 2 connected cards")
    shell.wait_for(lambda: shell.sees("2 running"), "the count in the status line")
    shell.wait_for(lambda: (world / "got").exists() and (world / "got").read_text().count("tick") > 3, "some lines")
    shell.choose(500, 600, "Stop everything that runs")
    shell.wait_for(lambda: not shell.sees("2 running"), "the end")
