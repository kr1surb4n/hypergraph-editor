"""Shared pieces for the tests that need no window."""

import pytest

from workspace_shell_dpg.session import CanvasSession


# A clock the test moves by hand.
class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


# Two folders that can look at each other: world (a.txt, sub) and world/sub (inner.txt).
@pytest.fixture
def world(tmp_path):
    folder = tmp_path / "world"
    (folder / "sub").mkdir(parents=True)
    (folder / "a.txt").write_text("alpha")
    (folder / "sub" / "inner.txt").write_text("inner words")
    return folder


# A session opened on the world, with a hand-moved clock.
@pytest.fixture
def session(world):
    session = CanvasSession(world, clock=Clock())
    yield session


# Add a portal to a session and point it somewhere.
@pytest.fixture
def add_portal():
    from workspace_shell_dpg.menu import add_portal_command

    def add(session, path, name="p1", x=1000, y=0, w=400, h=300):
        target = {"path": path, "kind": "folder_canvas"}
        result = session.run(add_portal_command(x, y, placement_id=name, w=w, h=h, target=target))
        assert result.ok
        return session.scene.card_by_id(name)

    return add
