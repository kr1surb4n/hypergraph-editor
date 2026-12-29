"""A film that plays in the real window."""

import shutil
import subprocess
import time

import pytest
from harness import ShellWindow
from workspace_shell_dpg.menu import set_representation_command
from workspace_shell_dpg.playing import lay_controls
from workspace_shell_dpg.session import CanvasSession


# The button plays, the pictures change on the screen, and space pauses.
@pytest.mark.skipif(shutil.which("ffplay") is None, reason="ffmpeg is not installed")
def test_film(screen, world):
    film = "color=red:size=320x180:rate=25:duration=2,format=yuv420p[a];color=blue:size=320x180:rate=25:duration=6,format=yuv420p[b];[a][b]concat"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", film, "-f", "lavfi", "-i", "sine=440:duration=8", str(world / "film.mp4")], check=True)
    session = CanvasSession(world)
    card = session.scene.find_card("fs:film.mp4")
    card.x, card.y, card.w, card.h = 300.0, 100.0, 400.0, 300.0
    assert session.run(set_representation_command("fs:film.mp4", "preview")).ok
    x, y, wide, high = lay_controls(300.0, 100.0, 400.0, 300.0)["play"]
    session.close()
    window = ShellWindow(screen, world)
    try:
        # The button is there as soon as the file was read.
        window.wait_for(lambda: min(window.colour(x + wide / 2, y + high / 2)) > 180, "the button")
        window.click(x + wide / 2, y + high / 2)
        for number, name in ((0, "red"), (2, "blue")):
            window.wait_for(lambda: (seen := window.colour(500, 260))[number] > 200 and seen[2 - number] < 60, f"the {name} part")
        # Paused, the film does not come to its end.
        window.key("space")
        time.sleep(7)
        assert window.colour(500, 260)[2] > 200
    finally:
        window.close()
