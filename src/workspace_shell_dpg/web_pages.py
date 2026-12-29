# Draws an HTML file with a browser of the system: without a window, without scripts, without the network, and with an empty profile.

from __future__ import annotations

import base64
import io
import json
import os
import select
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from PIL import Image

from workspace_shell_dpg import media
from workspace_shell_dpg.media import NotDone
from workspace_shell_dpg.page import Page, say

PAGES = (".html", ".htm", ".xhtml")
CHROMES = ("chromium", "chromium-browser", "google-chrome-stable", "google-chrome", "brave-browser", "microsoft-edge")

# How wide a page is drawn, how much of a high one is shown, and how high one strip of the picture is.
WIDTH, MOST_HIGH, STRIP = 900, 12_000, 400
# A browser may take so long, in seconds.
BROWSER_TIME = 20.0

# Every name leads nowhere, and what needs no name is sent to a door behind which nobody is.
_CLOSED = ["--host-resolver-rules=MAP * ~NOTFOUND", "--proxy-server=127.0.0.1:9", "--proxy-bypass-list=<-loopback>"]
_QUIET = ["--headless=new", "--disable-gpu", "--mute-audio", "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-background-networking", "--disable-sync", "--hide-scrollbars"]
_FIREFOX = {
    "javascript.enabled": False, "network.proxy.type": 1, "network.proxy.http": "127.0.0.1", "network.proxy.http_port": 9, "network.proxy.ssl": "127.0.0.1", "network.proxy.ssl_port": 9,
    "network.proxy.no_proxies_on": "", "network.proxy.allow_hijacking_localhost": True, "network.dns.disabled": True, "browser.shell.checkDefaultBrowser": False,
    "datareporting.policy.dataSubmissionEnabled": False, "toolkit.telemetry.enabled": False, "app.update.enabled": False,
}  # fmt: skip


# Puts the two pipes at the numbers 3 and 4 and becomes the browser. They are moved up first, so that none covers the other.
_START = "import fcntl, os, sys; one, two = (fcntl.fcntl(int(each), fcntl.F_DUPFD, 10) for each in sys.argv[1:3]); os.dup2(one, 3); os.dup2(two, 4); os.execvp(sys.argv[3], sys.argv[3:])"


class _Chrome:
    # Talks to a browser through two pipes. Nobody else can listen there.
    def __init__(self, program: str, profile: str):
        # The browser reads from 3 and writes to 4.
        theirs, self._to = os.pipe()
        self._from, back = os.pipe()
        self._until = time.monotonic() + BROWSER_TIME
        self._number, self._rest = 0, b""
        self.events: list[dict] = []
        words = [program, *_QUIET, *_CLOSED, f"--user-data-dir={profile}", "--remote-debugging-pipe", "about:blank"]
        try:
            self.process = subprocess.Popen(
                [sys.executable, "-I", "-S", "-c", _START, str(theirs), str(back), *words], pass_fds=(theirs, back), start_new_session=True,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )  # fmt: skip
        except OSError:
            self._shut()
            raise
        finally:
            os.close(theirs)
            os.close(back)
        with media._lock:
            media._working.add(self.process)

    # Close both pipes.
    def _shut(self) -> None:
        os.close(self._to)
        os.close(self._from)

    # Read the next message, or stop when it takes too long.
    def _hear(self) -> dict:
        while b"\0" not in self._rest:
            left = self._until - time.monotonic()
            if left <= 0 or not select.select([self._from], [], [], left)[0]:
                raise NotDone("The browser takes too long")
            data = os.read(self._from, 1 << 20)
            if not data:
                raise NotDone("The browser ended by itself")
            self._rest += data
        message, _end, self._rest = self._rest.partition(b"\0")
        return json.loads(message)

    # Ask for something and give the answer. What is told in between is kept.
    def ask(self, method: str, session: str | None = None, **given: Any) -> dict:
        self._number += 1
        words = json.dumps({"id": self._number, "method": method, "params": given, **({"sessionId": session} if session else {})}).encode() + b"\0"
        while words:
            words = words[os.write(self._to, words) :]
        while True:
            said = self._hear()
            if said.get("id") == self._number:
                if "error" in said:
                    raise NotDone(str(said["error"].get("message"))[:200])
                return said.get("result", {})
            self.events.append(said)

    # Wait until something is told.
    def wait_for(self, method: str) -> None:
        while not any(one.get("method") == method for one in self.events):
            self.events.append(self._hear())

    # End the browser with everything it started.
    def close(self) -> None:
        media._end(self.process)
        self.process.wait()
        with media._lock:
            media._working.discard(self.process)
        self._shut()


# Draw a page with Chromium or one of its relatives. Give the picture, and whether the page goes on.
def _with_chrome(program: str, path: Path, profile: str) -> tuple[bytes, bool]:
    browser = _Chrome(program, profile)
    try:
        target = browser.ask("Target.createTarget", url="about:blank")["targetId"]
        session = browser.ask("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        browser.ask("Emulation.setScriptExecutionDisabled", session, value=True)
        browser.ask("Emulation.setDeviceMetricsOverride", session, width=WIDTH, height=700, deviceScaleFactor=1, mobile=False)
        browser.ask("Page.enable", session)
        browser.events.clear()
        said = browser.ask("Page.navigate", session, url=path.resolve().as_uri())
        if said.get("errorText"):
            raise NotDone(said["errorText"])
        browser.wait_for("Page.loadEventFired")
        full = browser.ask("Page.getLayoutMetrics", session)["cssContentSize"]["height"]
        high = max(1, min(MOST_HIGH, round(full)))
        shot = browser.ask("Page.captureScreenshot", session, format="png", captureBeyondViewport=True, clip={"x": 0, "y": 0, "width": WIDTH, "height": high, "scale": 1})
        return base64.b64decode(shot["data"]), full > MOST_HIGH
    finally:
        browser.close()


# Draw a page with Firefox.
def _with_firefox(program: str, path: Path, profile: str) -> tuple[bytes, bool]:
    Path(profile, "user.js").write_text("".join(f"user_pref({json.dumps(name)}, {json.dumps(value)});\n" for name, value in _FIREFOX.items()))
    picture = Path(profile, "page.png")
    media.run_tool([program, "--headless", "--no-remote", "--profile", profile, "--window-size", str(WIDTH), "--screenshot", str(picture), path.resolve().as_uri()], limit=BROWSER_TIME, free=True)
    try:
        return picture.read_bytes(), False
    except OSError:
        raise NotDone("The browser made no picture") from None


# Find a browser: its path, and what draws with it.
def find_browser() -> tuple[str, Any] | None:
    for name in CHROMES:
        if (program := shutil.which(name)) is not None:
            return program, _with_chrome
    program = shutil.which("firefox") or shutil.which("firefox-esr")
    return (program, _with_firefox) if program is not None else None


# Show an HTML file as a finished page, as a picture in strips.
def read_web_page(path: Path, place: Path) -> Page:
    found = find_browser()
    if found is None:
        raise NotDone("To see this as a page, install chromium or firefox")
    program, draw = found
    # Browsers leave files behind while they end.
    with tempfile.TemporaryDirectory(prefix="hypergraph-browser-", ignore_cleanup_errors=True) as profile:
        data, more = draw(program, path, profile)
    strips = []
    with Image.open(io.BytesIO(data)) as image:
        whole = image.convert("RGB")
        more = more or whole.height > MOST_HIGH
        high = min(MOST_HIGH, whole.height)
        for top in range(0, high, STRIP):
            strip = media._new_picture(place)
            whole.crop((0, top, whole.width, min(high, top + STRIP))).save(strip)
            strips.append(strip)
        return Page((say("The page goes on"),) if more else (), strips=tuple(strips), size=(whole.width, high))
