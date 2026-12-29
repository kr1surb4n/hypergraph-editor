"""The demo project: it can be built, its notes tell the truth, and what it offers to run works."""

import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

from workspace_shell_dpg.session import CanvasSession

ROOT = Path(__file__).resolve().parents[2]


# Build the demo once for all tests here. They only look at it and run what it offers.
@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    folder = tmp_path_factory.mktemp("demo") / "demo"
    done = subprocess.run([sys.executable, ROOT / "examples/build_demo.py", folder], capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr
    return folder


# Give every canvas of the demo.
def canvases(demo):
    return sorted(place.parent for place in demo.rglob(".canvas") if place.is_dir())


# Run a card and wait until it has ended.
def run(session, card):
    assert session.run_script(card), session.message
    end = time.monotonic() + 30
    while session.script_state(session.scene.card_by_id(card.placement_id)) == "running" and time.monotonic() < end:
        session.tick()
        time.sleep(0.01)
    return session.output_of(session.scene.card_by_id(card.placement_id)).text


# Every part has a canvas, its links lead somewhere, and the files are the ones of the project.
def test_everything_is_there(demo):
    # Some parts have no files of their own, and git does not keep empty folders.
    assert not [one for one in (ROOT / "examples/demo").rglob("*") if one.is_dir() and not any(one.iterdir())]
    parts = {one.relative_to(demo).parts[0] for one in canvases(demo) if one != demo}
    assert {name[:2] for name in parts} == {f"{number:02}" for number in range(1, 15)}
    links = 0
    for folder in canvases(demo):
        session = CanvasSession(folder)
        for card in session.scene.cards:
            target = ((card.portal or {}).get("target") or {}).get("path")
            if target:
                links += 1
                assert (folder / target).is_dir(), (folder, target)
        session.close()
    assert links >= 14 + 2 + 2 + 1
    for name in ("11-django/django/forms/forms.py", "12-bash-in-c/alias.c", "12-bash-in-c/COPYING", "11-django/LICENSE"):
        assert (demo / name).read_bytes() == (ROOT / "examples/demo" / name).read_bytes()


# What a note calls by a name can be found in the editor under that name.
def test_the_notes_tell_the_truth(demo):
    editor = "\n".join(path.read_text() for path in (ROOT / "src/workspace_shell_dpg").glob("*.py"))
    named = set()
    for folder in canvases(demo):
        session = CanvasSession(folder)
        for card in session.scene.cards:
            words = card.note_text or ""
            named |= set(re.findall(r"\\*([^*\n]+?) ?…\\*", words)) | set(re.findall(r"→ \\*+([^*\n]+?)\\*", words))
        session.close()
    named = {one.strip("… ") for one in named}
    assert len(named) >= 12
    assert not {one for one in named if one not in editor}


# The connections of real code are found, also those written with the whole name of the package.
def test_real_code_is_connected(demo):
    for name, least in (("11-django/django/forms", 12), ("12-bash-in-c", 9), ("13-hypergraph-command/shop", 2)):
        session = CanvasSession(demo / name)
        assert sum(card.ends is not None for card in session.scene.cards) >= least, name
        session.close()


# The commands that end by themselves say what they should.
def test_what_can_be_run_works(demo):
    session = CanvasSession(demo / "13-hypergraph-command")
    said = {card.label: run(session, card) for card in session.scene.cards if card.kind == "command"}
    session.close()
    assert "basket.py" in said["How is the shop connected?"]
    assert "total" in said["What is in basket.py?"] and "sells" in said["Which relations are here?"]
    session = CanvasSession(demo / "07-commands")
    bars = next(card for card in session.scene.cards if card.label == "As bars")
    assert "apple: 3" in run(session, bars)
    greet = run(session, session.scene.card_by_id("fs:greet.sh"))
    session.close()
    assert "Hello, Kasia" in greet
    # The look of the table is a picture made by the script beside it.
    folder = demo / "08-your-own-looks"
    drawn = subprocess.run([sys.executable, "bars.py"], cwd=folder, stdin=(folder / "sales.csv").open(), capture_output=True, text=True, timeout=30).stdout
    assert drawn.startswith("<svg") and drawn.count("<rect") == 7 and "June" in drawn


# What the note about bash proposes can be done.
def test_c_can_be_taken_apart(demo):
    session = CanvasSession(demo / "12-bash-in-c")
    assert session.show_uml(session.scene.card_by_id("fs:command.h")).ok, session.message
    assert sum(card.placement_id.startswith("class:") for card in session.scene.cards) > 10
    session.close()


# A demo that is there is never written over.
def test_it_is_not_built_twice(demo):
    done = subprocess.run([sys.executable, ROOT / "examples/build_demo.py", demo], capture_output=True, text=True, timeout=60)
    assert done.returncode != 0 and "there already" in done.stderr
