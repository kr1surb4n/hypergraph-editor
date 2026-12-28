# Opens further windows of this program, one per folder. Each is a program of its own. No window code here.

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path


# Build the command that opens a folder in a new window, in one of the perspectives or a view, or only one group of it.
def command_for(folder: Path, perspective: str = "canvas", group: str | None = None, view: str | None = None) -> list[str]:
    options = [f"--{perspective}"] if perspective != "canvas" else []
    options += [f"--group={group}"] if group is not None else []
    options += [f"--view={view}"] if view is not None else []
    # With -P no Python file that happens to lie in the current folder is mistaken for a part of this program.
    return [sys.executable, "-P", "-m", "workspace_shell_dpg", *options, str(folder)]


class Windows:
    # Remember how a window is started; tests start something smaller.
    def __init__(self, command: Callable[..., list[str]] = command_for):
        self._command = command
        self.running: list[tuple[Path, subprocess.Popen]] = []

    # Open a folder in a new window. Give back the reason when it did not start.
    def open(self, folder: Path, perspective: str = "canvas", group: str | None = None, view: str | None = None) -> str | None:
        try:
            # In a session of its own the new window lives on when this one is closed.
            command = self._command(folder, perspective, group, *([view] if view is not None else []))
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, start_new_session=True)
        except OSError as error:
            return f"The new window did not open: {error.strerror or error}"
        self.running.append((folder, process))
        return None

    # Forget the windows that were closed. Give back the folders of those that ended with an error.
    def broken(self) -> list[Path]:
        ended = [(folder, process) for folder, process in self.running if process.poll() is not None]
        self.running = [entry for entry in self.running if entry not in ended]
        # A negative number means that somebody stopped it on purpose.
        return [folder for folder, process in ended if process.returncode > 0]
