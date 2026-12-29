"""The demo project: it can be built, its notes tell the truth, and what it offers to run works."""

import hashlib
import io
import re
import subprocess
import sys
import tarfile
import time
from dataclasses import replace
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
    # Code of others is neither kept in the project nor there before somebody asks for it.
    for place in (ROOT / "examples/demo", demo):
        for name in ("11-django", "12-bash-in-c"):
            assert {one.name for one in (place / name).rglob("*") if one.is_file() and ".canvas" not in one.parts} == {"ABOUT.md"}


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


# Import the script that downloads. It lies beside the one that builds.
@pytest.fixture
def getting(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "examples"))
    import get_sources

    return get_sources


# Let an archive with these files take the place of the real one. Nothing here uses the internet.
def pretend(getting, monkeypatch, tmp_path, name, files):
    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w:gz") as archive:
        for path, text in files.items():
            member = tarfile.TarInfo(path)
            member.size = len(text.encode())
            archive.addfile(member, io.BytesIO(text.encode()))
    (tmp_path / "it.tar.gz").write_bytes(packed.getvalue())
    source = replace(getting.SOURCES[name], url=(tmp_path / "it.tar.gz").as_uri(), sha256=hashlib.sha256(packed.getvalue()).hexdigest())
    monkeypatch.setitem(getting.SOURCES, name, source)


# Something like Django, with the names that the demo uses. The last three must not be taken.
DJANGO = {
    "django-5.2.9/LICENSE": "terms",
    "django-5.2.9/django/__init__.py": "",
    "django-5.2.9/django/forms/__init__.py": "from django.forms.forms import Form\n",
    "django-5.2.9/django/forms/forms.py": "from django.forms.fields import Field\nclass Form:\n    pass\n",
    "django-5.2.9/django/forms/fields.py": "class Field:\n    pass\n",
    "django-5.2.9/django/dispatch/__init__.py": "",
    "django-5.2.9/django/core/__init__.py": "",
    "django-5.2.9/django/core/validators.py": "",
    "django-5.2.9/django/core/paginator.py": "class Paginator:\n    def page(self):\n        pass\n",
    "django-5.2.9/django/core/other.py": "",
    "django-5.2.9/django/forms/../../../../out.py": "",
    "django-5.2.9/django/forms/deep/inside.py": "",
}


# Downloaded Python code is put in its place, connected and drawn, and not written over later.
def test_django_is_downloaded(demo, getting, monkeypatch, tmp_path):
    pretend(getting, monkeypatch, tmp_path, "django", DJANGO)
    folder = demo / "11-django"
    getting.get("django", folder)
    there = {one.relative_to(folder / "django").as_posix() for one in (folder / "django").rglob("*") if one.is_file() and ".canvas" not in one.parts}
    assert there == {"LICENSE", "__init__.py", "forms/__init__.py", "forms/forms.py", "forms/fields.py", "dispatch/__init__.py", "core/__init__.py", "core/validators.py", "core/paginator.py"}
    session = CanvasSession(folder / "django/forms")
    assert sum(card.ends is not None for card in session.scene.cards) == 2
    assert not any("Nothing is here yet" in (card.note_text or "") for card in session.scene.cards)
    session.close()
    session = CanvasSession(folder / "django/core")
    assert any(card.placement_id.startswith("class:") for card in session.scene.cards)
    session.close()
    with pytest.raises(SystemExit, match="here already"):
        getting.get("django", folder)


# The same with C, where the notes also propose a diagram.
def test_bash_is_downloaded(demo, getting, monkeypatch, tmp_path):
    files = {"COPYING": "terms", "command.h": "struct word { int flags; };\n", "alias.h": "struct alias { char *name; };\n", "alias.c": '#include "alias.h"\n#include "command.h"\n', "shell.c": ""}
    pretend(getting, monkeypatch, tmp_path, "bash", {f"bash-5.3/{name}": text for name, text in files.items()})
    getting.get("bash", demo / "12-bash-in-c")
    assert (demo / "12-bash-in-c/bash/COPYING").read_text() == "terms" and not (demo / "12-bash-in-c/bash/shell.c").exists()
    session = CanvasSession(demo / "12-bash-in-c/bash")
    assert sum(card.ends is not None for card in session.scene.cards) == 2
    assert session.show_uml(session.scene.card_by_id("fs:command.h")).ok, session.message
    session.close()


# A changed archive and a missing one change nothing.
def test_bad_downloads(getting, monkeypatch, tmp_path):
    pretend(getting, monkeypatch, tmp_path, "bash", {"bash-5.3/COPYING": "terms"})
    good = getting.SOURCES["bash"]
    for bad, words in ((replace(good, sha256="0" * 64), "not the expected archive"), (replace(good, url=(tmp_path / "none").as_uri()), "could not be downloaded")):
        monkeypatch.setitem(getting.SOURCES, "bash", bad)
        with pytest.raises(SystemExit, match=words):
            getting.get("bash", tmp_path / "part")
        assert not (tmp_path / "part").exists()


# The connections of the small shop are found.
def test_code_is_connected(demo):
    session = CanvasSession(demo / "13-hypergraph-command/shop")
    assert sum(card.ends is not None for card in session.scene.cards) == 2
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


# A demo that is there is never written over.
def test_it_is_not_built_twice(demo):
    done = subprocess.run([sys.executable, ROOT / "examples/build_demo.py", demo], capture_output=True, text=True, timeout=60)
    assert done.returncode != 0 and "there already" in done.stderr
