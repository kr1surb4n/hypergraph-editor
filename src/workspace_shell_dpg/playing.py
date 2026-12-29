# Plays one film or sound with the help of ffmpeg and ffplay. The sound says where one is, and the pictures follow it.

from __future__ import annotations

import os
import re
import shutil
import subprocess
import threading
import time
from array import array
from collections import deque
from pathlib import Path

from workspace_shell_dpg import media
from workspace_shell_dpg.page import Reel

# So many pictures a second, how big they are on small and on big cards, and how many are kept ready.
RATE = 25
SMALL, BIG = (640, 360), (960, 540)
READY = 10
_PLACE = re.compile(rb"(-?\d+\.\d+) [MA]-")


class Player:
    # Play one file. Nothing starts before `play`.
    def __init__(self, path: Path, reel: Reel, volume: int = 100, size: tuple[int, int] = SMALL):
        self.path, self.reel, self.volume, self.size = path, reel, volume, size
        # What went wrong, in words for the user.
        self.trouble = ""
        self.playing = False
        # The picture that is shown now, as numbers between 0 and 1: red, green, blue, and how solid.
        self.picture: array | None = None
        self._at = 0.0
        self._change = threading.Condition()
        self._programs: list[subprocess.Popen] = []
        # Counts the starts, so that a thread of an old one knows that nobody waits for it.
        self._run = 0
        self._begin()

    # Forget what belonged to the last start.
    def _begin(self) -> None:
        self._pictures: deque[tuple[float, array]] = deque()
        # What the sound told last: its place, and when that was. Without sound this is when the first picture came.
        self._told: tuple[float, float] | None = None
        self._heard = self.reel.sound
        self._no_more = not self.reel.film

    # Start one of the programs. It ends together with the editor.
    def _program(self, words: list[str], **pipes: object) -> subprocess.Popen:
        if shutil.which(words[0]) is None:
            raise media.NotDone("To play this, install ffmpeg")
        guard = ["setpriv", "--pdeathsig", "KILL"] if shutil.which("setpriv") else []
        guard += ["prlimit", f"--as={media.TOOL_MEMORY}"] if shutil.which("prlimit") else []
        one = subprocess.Popen([*guard, *words], env={**os.environ, "LC_ALL": "C.UTF-8"}, start_new_session=True, **{"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, **pipes})
        self._programs.append(one)
        return one

    # Play from a place on, or go on from where one is.
    def play(self, at: float | None = None) -> None:
        self.pause()
        self._at = max(0.0, self._at if at is None else at)
        if self.reel.length and self._at >= self.reel.length - 0.05:
            self._at = 0.0
        self._begin()
        self._run += 1
        self.trouble = ""
        source = ["ffmpeg", "-v", "error", "-nostdin", "-protocol_whitelist", "file", "-ss", f"{self._at:.3f}", "-i", f"file:{self.path}"]
        try:
            if self.reel.sound:
                sound = self._program([*source, "-map", "0:a:0", "-ac", "2", "-f", "wav", "-"], stdout=subprocess.PIPE)
                speaker = self._program(
                    ["ffplay", "-hide_banner", "-loglevel", "error", "-stats", "-nodisp", "-autoexit", "-volume", str(self.volume), "-protocol_whitelist", "pipe", "-f", "wav", "-i", "pipe:0"],
                    stdin=sound.stdout, stderr=subprocess.PIPE,
                )  # fmt: skip
                # Only the player may hold the pipe, or its end is never seen.
                sound.stdout.close()
                threading.Thread(target=self._listen, args=(self._run, speaker, self._at), daemon=True).start()
            if self.reel.film:
                wide, high = self.size
                fit = f"scale={wide}:{high}:force_original_aspect_ratio=decrease,pad={wide}:{high}:(ow-iw)/2:(oh-ih)/2:color=black,fps={RATE}"
                film = self._program([*source, "-map", "0:V:0", "-an", "-vf", fit, "-f", "rawvideo", "-pix_fmt", "gbrpf32le", "-"], stdout=subprocess.PIPE)
                threading.Thread(target=self._watch, args=(self._run, film, self._at), daemon=True).start()
        except (OSError, media.NotDone) as error:
            self._end()
            self.trouble = str(error)
            return
        self.playing = True

    # Listen to what the player says about its place, until it ends.
    def _listen(self, run: int, speaker: subprocess.Popen, start: float) -> None:
        said = b""
        while data := os.read(speaker.stderr.fileno(), 4096):
            said = (said + data)[-4096:]
            found = _PLACE.findall(said)
            with self._change:
                if self._run != run:
                    break
                if found and float(found[-1]) >= 0:
                    self._told = (start + float(found[-1]), time.monotonic())
        speaker.stderr.close()
        with self._change:
            if self._run == run:
                # A film goes on without a loudspeaker.
                if self._told is None and self._pictures:
                    self._told = (start, time.monotonic())
                self._heard = False

    # Take the pictures as they come, and wait when enough are ready.
    def _watch(self, run: int, film: subprocess.Popen, start: float) -> None:
        dots = self.size[0] * self.size[1]
        number = 0
        while len(data := film.stdout.read(dots * 12)) == dots * 12:
            # The colours come one after the other: green, blue, red.
            flat, picture = array("f"), array("f", [1.0]) * (dots * 4)
            flat.frombytes(data)
            picture[1::4], picture[2::4], picture[0::4] = flat[:dots], flat[dots : 2 * dots], flat[2 * dots :]
            with self._change:
                while self._run == run and len(self._pictures) >= READY:
                    self._change.wait()
                if self._run != run:
                    break
                self._pictures.append((start + number / RATE, picture))
                if self._told is None and not self._heard:
                    self._told = (start, time.monotonic())
            number += 1
        film.stdout.close()
        with self._change:
            if self._run == run:
                self._no_more = True

    # Say where one is, in seconds.
    @property
    def at(self) -> float:
        with self._change:
            return self._place()

    # The same, while nobody else may change it.
    def _place(self) -> float:
        if not self.playing or self._told is None:
            return self._at
        place, when = self._told
        ago = time.monotonic() - when
        # The sound tells its place often; when it stops doing so it stands still.
        now = place + (min(ago, 0.25) if self._heard else ago)
        return min(now, self.reel.length) if self.reel.length else now

    # Bring the picture up to now, and notice the end. Say whether there is a new picture.
    def step(self) -> bool:
        if not self.playing:
            return False
        new = False
        with self._change:
            now = self._place()
            while self._pictures and self._told is not None and self._pictures[0][0] <= now + 0.5 / RATE:
                self.picture, new = self._pictures.popleft()[1], True
                self._change.notify_all()
            over = self._no_more and not self._pictures and not self._heard
            silent = over and self._told is None
        if over:
            self._end()
            # From the end one starts again at the beginning.
            self._at, self.picture = 0.0, None
            if silent:
                self.trouble = "This cannot be played here"
        return new

    # Stop for a while and stay where one is.
    def pause(self) -> None:
        with self._change:
            self._at = self._place()
        self._end()

    # End all programs of this start.
    def _end(self) -> None:
        with self._change:
            self.playing = False
            self._run += 1
            self._pictures.clear()
            self._change.notify_all()
        for one in self._programs:
            media._end(one)
            one.wait()
        self._programs.clear()

    # Make it louder or quieter, from 0 to 100.
    def set_volume(self, volume: int) -> None:
        self.volume = max(0, min(100, volume))
        # The player takes a loudness only when it starts.
        if self.playing and self.reel.sound:
            self.play()


# ---- the controls on the card ----

# How high they are, how much room the button takes, and what is left free for the corner that resizes the card.
CONTROLS, BUTTON, CORNER = 28.0, 30.0, 22.0
# How much room the time and the loudness take, and how thick a bar is.
TIME, LOUDNESS, THICK = 86.0, 56.0, 8.0

Rect = tuple[float, float, float, float]


# Lay out the controls at the bottom of a card: left, top, width and height of each. What has no room is left out.
def lay_controls(x: float, y: float, w: float, h: float) -> dict[str, Rect]:
    if w < BUTTON + CORNER or h < 2 * CONTROLS:
        return {}
    top = y + h - CONTROLS
    found = {"play": (x + 4.0, top, BUTTON, CONTROLS)}
    left, right = x + 4.0 + BUTTON + 4.0, x + w - CORNER
    if right - left > TIME + LOUDNESS + 60.0:
        found["volume"] = (right - LOUDNESS, top, LOUDNESS, CONTROLS)
        right -= LOUDNESS + 12.0
    if right - left > TIME + 40.0:
        found["time"] = (left, top, TIME, CONTROLS)
        left += TIME + 4.0
    if right - left > 20.0:
        found["place"] = (left, top, right - left, CONTROLS)
    return found


# Say which control lies at a point, and how far along it that is, from 0 to 1.
def control_at(controls: dict[str, Rect], x: float, y: float) -> tuple[str, float] | None:
    for name, (left, top, wide, high) in controls.items():
        if left <= x <= left + wide and top <= y <= top + high and name != "time":
            return name, share_of((left, top, wide, high), x)
    return None


# Say how far along a control a place is, from 0 to 1.
def share_of(rect: Rect, x: float) -> float:
    return max(0.0, min(1.0, (x - rect[0]) / rect[2]))
