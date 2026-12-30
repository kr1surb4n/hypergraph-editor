"""Drives the real shell window with a real mouse and keyboard on a private virtual screen.

The screen is a throwaway Xvfb display, so nothing ever appears on, or touches, the
desktop of the person running the tests.
"""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageGrab

from workspace_shell_dpg.persistence import read_document

APP = Path(__file__).with_name("app_under_test.py")
SCREEN_W, SCREEN_H = 1200, 900


# Let only one screen start or stop at a time, because two at once may take the same number.
@contextlib.contextmanager
def _one_at_a_time():
    with open(Path(tempfile.gettempdir()) / f"hypergraph-screens-{os.getuid()}.lock", "w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


class VirtualScreen:
    # Start a private X display on a number the server picks itself.
    def __init__(self) -> None:
        with _one_at_a_time():
            self._start()

    # Start the server and wait until it says its number.
    def _start(self) -> None:
        read_fd, write_fd = os.pipe()
        # Without -noreset the server starts over whenever its last client leaves, which every xdotool call does.
        size = f"{SCREEN_W}x{SCREEN_H}x24"
        self.process = subprocess.Popen(
            ["Xvfb", "-displayfd", str(write_fd), "-screen", "0", size, "-nolisten", "tcp", "-noreset"],
            pass_fds=[write_fd],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        os.close(write_fd)
        # The server writes its number once it is ready to accept windows.
        with os.fdopen(read_fd) as pipe:
            self.name = f":{pipe.readline().strip()}"

    # Stop the private display.
    def close(self) -> None:
        with _one_at_a_time():
            self.process.terminate()
            self.process.wait(timeout=10)


class ShellWindow:
    # Open the shell on one folder and wait until its canvas is on screen.
    def __init__(self, screen: VirtualScreen, folder: Path) -> None:
        self.folder = Path(folder)
        self.display = screen.name
        # Draw in software on one thread, so several windows can run side by side without fighting.
        env = dict(os.environ, DISPLAY=screen.name, LIBGL_ALWAYS_SOFTWARE="1", LP_NUM_THREADS="1")
        env.pop("WAYLAND_DISPLAY", None)
        self.errors = open(self.folder.parent / f"{self.folder.name}.stderr.txt", "w+")
        self.process = subprocess.Popen(
            [sys.executable, str(APP), str(folder)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self.errors,
            text=True,
            env=env,
        )
        self.env = env
        self.wait_for(lambda: self.window_origin() is not None, "the window to open")
        self.wait_for(lambda: self.widget(alias="canvas_drawlist") is not None, "the canvas to draw")
        # There is no window manager on the private screen, so hand over the keyboard ourselves.
        self._xdo("search", "--onlyvisible", "--name", "Hypergraph Workspace", "windowfocus")
        # Let the first frames settle before touching anything.
        time.sleep(0.3)

    # Send one command to the virtual mouse and keyboard.
    def _xdo(self, *args: object) -> str:
        done = subprocess.run(["xdotool", *map(str, args)], capture_output=True, text=True, env=self.env)
        return done.stdout

    # Say where the shell window sits on the screen, or None before it exists.
    def window_origin(self) -> tuple[int, int] | None:
        out = self._xdo("search", "--onlyvisible", "--name", "Hypergraph Workspace", "getwindowgeometry", "--shell")
        values = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
        return (int(values["X"]), int(values["Y"])) if "X" in values else None

    # Try a check again and again until it holds or time runs out.
    def wait_for(self, check, what: str, timeout: float = 10.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            assert self.process.poll() is None, f"the shell died: {self.error_text()}"
            result = check()
            if result:
                return result
            time.sleep(0.05)
        raise AssertionError(f"timed out waiting for {what}; errors: {self.error_text()}")

    # Read what the shell printed as errors so far.
    def error_text(self) -> str:
        self.errors.flush()
        return Path(self.errors.name).read_text()

    # Ask the running shell for all its visible widgets.
    def widgets(self) -> list[dict]:
        return self._ask("widgets")

    # Ask the running shell one question.
    def _ask(self, question: str):
        self.process.stdin.write(question + "\n")
        self.process.stdin.flush()
        answer = self.process.stdout.readline()
        # No answer means that the program ended. A negative number names the signal that ended it.
        assert answer, f"the shell ended with {self.process.wait(timeout=5)}: {self.error_text()}"
        return json.loads(answer)

    # Find one visible widget by its text or its alias.
    def widget(self, text: str | None = None, alias: str | None = None) -> dict | None:
        for item in self.widgets():
            if (text is not None and item["text"] == text) or (alias is not None and item["alias"] == alias):
                return item
        return None

    # Say whether some visible widget contains these words.
    def sees(self, words: str) -> bool:
        return any(words in item["text"] for item in self.widgets())

    # Wait until a dialog's text field really has the keyboard; it is visible a few frames earlier.
    def wait_for_editor(self) -> None:
        self.wait_for(lambda: (self.widget(alias="popup_answer") or {}).get("active"), "the text field to take the keyboard")

    # Wait until a note can be written on its card.
    def wait_for_note(self) -> None:
        listens = lambda: any(item["active"] for item in self.widgets() if item["alias"].startswith("typing_"))
        self.wait_for(lambda: self.sees("Writing a note") and listens(), "the note to take the keyboard")

    # Turn a place on the unmoved, unzoomed canvas into a place on the screen.
    def at(self, world_x: float, world_y: float) -> tuple[int, int]:
        ox, oy = self.window_origin()
        cx, cy = self.widget(alias="canvas_drawlist")["min"]
        return round(ox + cx + world_x), round(oy + cy + world_y)

    # Find the middle of a saved card on a canvas that was just fitted into the window (Home key).
    def on_screen(self, record: dict) -> tuple[float, float]:
        from workspace_shell_dpg.session import CanvasSession

        # Fit the saved canvas the same way the window did.
        twin = CanvasSession(self.folder)
        twin.fit(*self.widget(alias="canvas_drawlist")["size"])
        return twin.camera.world_to_screen(record["x"] + record["w"] / 2, record["y"] + record["h"] / 2)

    # Move the pointer to a canvas place and give the window a moment to notice.
    def move(self, x: float, y: float) -> None:
        self._xdo("mousemove", *self.at(x, y))
        time.sleep(0.08)

    # Click a canvas place with the left (1), middle (2) or right (3) button.
    def click(self, x: float, y: float, button: int = 1) -> None:
        self.move(x, y)
        self._press(button)

    # Press and release one mouse button slowly enough for the window to see both.
    def _press(self, button: int) -> None:
        self._xdo("mousedown", button)
        time.sleep(0.06)
        self._xdo("mouseup", button)
        time.sleep(0.15)

    # Double-click a canvas place.
    def double_click(self, x: float, y: float) -> None:
        self.move(x, y)
        self._xdo("click", "--repeat", 2, "--delay", 90, 1)
        time.sleep(0.25)

    # Drag from one canvas place to another with the left button.
    def drag(self, start: tuple[float, float], end: tuple[float, float], button: int = 1) -> None:
        self.move(*start)
        self._xdo("mousedown", button)
        time.sleep(0.08)
        # Go there in steps, like a hand would.
        for step in range(1, 6):
            t = step / 5
            self.move(start[0] + (end[0] - start[0]) * t, start[1] + (end[1] - start[1]) * t)
        self._xdo("mouseup", button)
        time.sleep(0.2)

    # Turn the mouse wheel over a canvas place; positive goes up.
    def wheel(self, x: float, y: float, clicks: int) -> None:
        self.move(x, y)
        for _ in range(abs(clicks)):
            self._xdo("click", 4 if clicks > 0 else 5)
            time.sleep(0.06)
        time.sleep(0.1)

    # Click a visible button by its label.
    def press(self, label: str) -> None:
        self._click_on(self.wait_for(lambda: self.widget(text=label), f"the button {label!r}"))

    # Click a visible widget by its alias, such as a field for typing.
    def click_widget(self, alias: str) -> None:
        self._click_on(self.wait_for(lambda: self.widget(alias=alias), f"the widget {alias!r}"))

    # Click the middle of a widget.
    def _click_on(self, item: dict) -> None:
        ox, oy = self.window_origin()
        (x, y), (w, h) = item["min"], item["size"]
        self._xdo("mousemove", round(ox + x + w / 2), round(oy + y + h / 2))
        time.sleep(0.12)
        self._press(1)

    # Right-click a canvas place and choose one menu entry.
    def choose(self, x: float, y: float, label: str) -> None:
        self.click(x, y, button=3)
        self.press(label)

    # Press a key or a key combination such as ctrl+z.
    def key(self, combo: str) -> None:
        self._let_it_listen()
        *held, last = combo.split("+")
        # Hold Ctrl or Shift for a few frames like a finger does; released within one frame, the window may miss it.
        for name in held:
            self._xdo("keydown", name)
            time.sleep(0.1)
        self._xdo("key", "--delay", 40, last)
        time.sleep(0.1)
        for name in reversed(held):
            self._xdo("keyup", name)
        time.sleep(0.1)

    # Hold one key down for so many seconds.
    def hold(self, name: str, seconds: float) -> None:
        self._let_it_listen()
        self._xdo("keydown", name)
        time.sleep(seconds)
        self._xdo("keyup", name)
        time.sleep(0.3)

    # Say whether nothing waits for the keyboard. A text that was just opened gets it a few frames after it is seen.
    def _is_listening(self) -> bool:
        shown = self.widgets()
        return any(item["active"] for item in shown) or not any(item["alias"].startswith("typing_") for item in shown)

    # Wait until a shown text had the keyboard for a few frames: a click takes it away, and Enter is ignored in the first
    # frame after it is back. Under an open menu the text does not get it, so the waiting ends after some more frames.
    def _let_it_listen(self) -> None:
        if not any(item["alias"].startswith("typing_") for item in self.widgets()):
            return
        begin = since = self._ask("frame")
        while (now := self._ask("frame")) < begin + 15 and now < since + 4:
            if not self._is_listening():
                since = now
            time.sleep(0.005)

    # Type text into whatever has the focus.
    def type(self, text: str) -> None:
        self.wait_for(self._is_listening, "the text to take the keyboard")
        self._let_it_listen()
        self._xdo("type", "--delay", 25, "--", text)
        time.sleep(0.2)

    # Take a picture of the whole virtual screen.
    def picture(self, save_as: Path | None = None) -> Image.Image:
        image = ImageGrab.grab(xdisplay=self.display)
        if save_as is not None:
            image.save(save_as)
        return image

    # Read the colour drawn at one canvas place.
    def colour(self, x: float, y: float) -> tuple[int, int, int]:
        return self.picture().getpixel(self.at(x, y))[:3]

    # Read the saved canvas, or None when nothing was saved yet.
    def saved(self, folder: Path | None = None) -> dict | None:
        return read_document(folder or self.folder)

    # Find one saved card by its file name or label.
    def saved_card(self, name: str) -> dict | None:
        document = self.saved() or {}
        for card in document.get("cards", []) + document.get("portals", []) + document.get("proxies", []):
            if name in (card.get("source_path"), card.get("label"), card.get("placement_id")):
                return card
        return None

    # Close the shell and make sure no hidden error was printed on the way.
    def close(self, allow_errors: bool = False) -> None:
        self.process.terminate()
        self.process.wait(timeout=10)
        errors = self.error_text()
        self.errors.close()
        if not allow_errors:
            assert "Traceback" not in errors, errors
