"""A folder in a second real window."""

import os
import signal
import subprocess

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
