"""A folder in a second real window."""

import os
import signal
import subprocess

from harness import ShellWindow, VirtualScreen
from test_relations_window import relate

# The cards lie in name order: alpha.txt, beta.md / other, red.png.
OTHER = (70, 170)


# List the programs that a program started.
def children(pid):
    out = subprocess.run(["pgrep", "-P", str(pid)], capture_output=True, text=True).stdout
    return [int(line) for line in out.split()]


# Say whether a program still runs.
def runs(pid):
    try:
        with open(f"/proc/{pid}/stat") as file:
            return file.read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


# The graph of this very folder opens beside the canvas, and what is done here shows there.
def test_the_graph_beside_the_canvas(shell, world):
    started = []
    try:
        shell.choose(700, 500, "Graph in a new window")
        started = shell.wait_for(lambda: children(shell.process.pid), "the second program")
        name = "^world · graph — Hypergraph Workspace$"
        shell.wait_for(lambda: shell._xdo("search", "--onlyvisible", "--name", name).split(), "the graph", timeout=20)
    finally:
        for pid in started:
            os.kill(pid, signal.SIGTERM)
    # A second window that can be asked what it shows, on a screen of its own.
    second_screen = VirtualScreen()
    try:
        second = ShellWindow(second_screen, world)
        second.key("g")
        second.wait_for(lambda: second.sees("No relations here yet"), "the empty graph")
        # The other window lay on top of this one, so take the keyboard back.
        shell._xdo("search", "--onlyvisible", "--name", "^world — ", "windowfocus")
        relate(shell)
        second.wait_for(lambda: second.sees("Graph · 2 things · 1 relation"), "the relation to arrive")
        # And back: undo is not shared, but removing in the graph is.
        second.press("Relations")
        second.wait_for_editor()
        second.key("Return")
        second.wait_for(lambda: second.sees("1 selected"), "the relation to be chosen")
        second.key("Delete")
        shell.wait_for(lambda: not shell.sees("1 relation"), "the relation to go")
        second.close()
    finally:
        second_screen.close()


# The folder opens in its own window, named after it; this window stays, and closing it leaves the other open.
def test_open_in_a_new_window(shell):
    title = lambda name: shell._xdo("search", "--onlyvisible", "--name", f"^{name} — Hypergraph Workspace$").split()
    shell.wait_for(lambda: title("world"), "the name of this window")
    started = []
    try:
        shell.choose(*OTHER, "Open in new window")
        started = shell.wait_for(lambda: children(shell.process.pid), "the second program")
        shell.wait_for(lambda: title("other"), "the second window", timeout=20)
        assert title("world") and shell.sees("“other” opens in a new window")
        shell.process.send_signal(signal.SIGTERM)
        shell.process.wait(timeout=10)
        assert runs(started[0]) and title("other")
    finally:
        for pid in started:
            os.kill(pid, signal.SIGTERM)
