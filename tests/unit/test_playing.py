"""Films and sounds that play, with a sound device that is silent."""

import shutil
import subprocess
import time

import pytest
from workspace_shell_dpg.drawing import Picture, Words, draw_canvas
from workspace_shell_dpg.interaction import LEFT, CanvasInput
from workspace_shell_dpg.menu import build_context_menu, set_representation_command
from workspace_shell_dpg.playing import Player, Reel, control_at, lay_controls
from workspace_shell_dpg.session import CanvasSession

pytestmark = pytest.mark.skipif(shutil.which("ffplay") is None, reason="ffmpeg is not installed")


# Make a film: one second red, then green for the rest, with a tone. Either part can be left out.
def make(path, length=3, film=True, sound=True):
    words = ["ffmpeg", "-v", "error", "-y"]
    if film:
        words += ["-f", "lavfi", "-i", f"color=red:size=320x180:rate=25:duration=1,format=yuv420p[a];color=green:size=320x180:rate=25:duration={length - 1},format=yuv420p[b];[a][b]concat"]
    if sound:
        words += ["-f", "lavfi", "-i", f"sine=440:duration={length}"]
    subprocess.run([*words, str(path)], check=True)
    return path


# Let a player work until something is so.
def until(player, true, limit=8.0):
    end = time.monotonic() + limit
    while not true():
        assert time.monotonic() < end, f"at {player.at}, {player.trouble}"
        player.step()
        time.sleep(0.005)


# Say whether the middle of the picture is red.
def is_red(player):
    middle = (player.size[1] // 2 * player.size[0] + player.size[0] // 2) * 4
    red, green, _blue, solid = player.picture[middle : middle + 4]
    assert solid == 1.0
    return red > 0.8 and green < 0.2


# The pictures follow the sound; pause keeps the place, and playing goes on from there.
def test_film(tmp_path):
    player = Player(make(tmp_path / "a.mp4"), Reel(3.0, True, True))
    assert not player.playing and player.at == 0
    player.play()
    until(player, lambda: player.at > 0.4)
    assert is_red(player)
    player.pause()
    kept = player.at
    time.sleep(0.2)
    assert player.at == kept and 0.4 < kept < 1.0 and player._programs == []
    player.play()
    until(player, lambda: player.at > 1.3)
    assert not is_red(player)
    player.play(0.2)
    until(player, lambda: player.at > 0.4)
    assert is_red(player)
    # A place near the end, and then the end itself.
    player.play(2.6)
    until(player, lambda: not player.playing)
    assert player.at == 0 and player.picture is None and player.trouble == ""


# A film without sound follows the clock, and a sound without pictures tells its place.
@pytest.mark.parametrize(("name", "film"), [("a.mp4", True), ("a.wav", False)])
def test_one_part(tmp_path, name, film):
    player = Player(make(tmp_path / name, 2, film, not film), Reel(2.0, film, not film))
    began = time.monotonic()
    player.play()
    until(player, lambda: not player.playing)
    assert 1.7 < time.monotonic() - began < 4.0 and player.trouble == ""


# Without a loudspeaker a film is still seen.
def test_no_loudspeaker(tmp_path, monkeypatch):
    monkeypatch.setenv("SDL_AUDIODRIVER", "nothing-like-it")
    player = Player(make(tmp_path / "a.mp4", 2), Reel(2.0, True, True))
    player.play()
    until(player, lambda: player.at > 1.3)
    assert not is_red(player)
    until(player, lambda: not player.playing)


# What cannot be played says so and leaves nothing behind.
def test_damaged(tmp_path):
    (tmp_path / "a.mp3").write_bytes(b"no sound at all" * 100)
    player = Player(tmp_path / "a.mp3", Reel(0.0, False, True))
    player.play()
    until(player, lambda: not player.playing)
    assert "cannot be played" in player.trouble and player._programs == []


def test_controls():
    laid = lay_controls(10, 20, 400, 300)
    assert set(laid) == {"play", "time", "place", "volume"}
    left, top, wide, high = laid["place"]
    assert control_at(laid, left + wide / 4, top + high / 2) == ("place", 0.25)
    assert control_at(laid, 409, 319) is None and control_at(laid, 100, 30) is None
    assert set(lay_controls(0, 0, 60, 100)) == {"play"} and lay_controls(0, 0, 20, 20) == {}


# On the canvas: nothing plays by itself, the button plays and pauses, the bar goes to a place, and leaving ends it.
def test_on_the_canvas(tmp_path):
    make(tmp_path / "a.mp4")
    session = CanvasSession(tmp_path)
    card = session.scene.find_card("fs:a.mp4")
    card.x, card.y, card.w, card.h = 0.0, 0.0, 400.0, 300.0
    assert session.run(set_representation_command("fs:a.mp4", "preview")).ok
    pointer = CanvasInput(session)

    # Draw until something is seen.
    def sees(true):
        for _again in range(800):
            session.tick()
            if true(ops := draw_canvas(session, 1000, 800)):
                return ops
            time.sleep(0.01)
        raise AssertionError("not seen")

    # Click on a control, some part along it.
    def click(name, share=0.5):
        left, top, wide, high = lay_controls(*session.scene.bounds("fs:a.mp4"))[name]
        place = session.camera.world_to_screen(left + wide * share, top + high / 2)
        pointer.press(LEFT, *place)
        pointer.release(LEFT, *place)

    sees(lambda ops: any(isinstance(op, Words) and op.text == "0:00 / 0:03" for op in ops))
    assert session.player is None
    click("play")
    assert session.player.playing
    sees(lambda ops: any(isinstance(op, Picture) and op.key[0] == "film" for op in ops))
    items = [item.label for section in build_context_menu(card, session.registry, playing=session.play_label(card)).sections for item in section.items]
    assert "Pause   Space" in items
    click("play")
    assert not session.player.playing and session.play_label(card) == "Play"
    click("place", 0.8)
    assert session.player.playing and session.player.at == pytest.approx(2.4, abs=0.3)
    click("volume", 0.3)
    assert session.volume == pytest.approx(30, abs=1) and session.player.volume == session.volume
    # The card did not move by all of this.
    assert (card.x, card.y) == (0.0, 0.0)
    player = session.player
    session.reload()
    assert session.player is None and not player.playing and player._programs == []
    session.close()
