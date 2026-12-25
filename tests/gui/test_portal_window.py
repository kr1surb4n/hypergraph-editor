"""Portals in the real window: choosing a target, entering, coming back, looking inside."""

import pytest


# Put a portal on the canvas and point it at the other folder.
@pytest.fixture
def portal(shell):
    shell.choose(500, 400, "Add portal placeholder")
    shell.wait_for(lambda: (shell.saved() or {}).get("portals"), "the portal")
    shell.choose(520, 420, "Set target…")
    shell.wait_for(lambda: shell.widget(text="Browse"), "the dialog")
    shell.type("other")
    shell.press("OK")
    shell.wait_for(lambda: target(shell).get("path") == "other", "the target")
    return shell


# Read where the only portal points.
def target(shell):
    return shell.saved()["portals"][0]["portal"]["target"]


# Read the saved look-inside state of the only portal.
def projection(shell):
    return shell.saved()["portals"][0]["portal"]["view_state"].get("projection", {})


# Entering shows the other folder, and the trail leads back.
def test_enter_and_come_back(portal):
    portal.choose(520, 420, "Enter")
    portal.wait_for(lambda: portal.widget(text=">"), "the trail")
    portal.press("world")
    portal.wait_for(lambda: portal.widget(text=">") is None, "the way back")
    assert not (portal.folder / "other" / ".canvas").exists(), "walking through a folder must not write into it"


# A portal with no target says so and stays put.
def test_enter_without_target_explains(shell):
    shell.choose(500, 400, "Add portal placeholder")
    shell.choose(520, 420, "Enter")
    shell.wait_for(lambda: shell.sees("no target"), "the explanation")
    shell.press("OK")


# The wheel inside an open portal zooms the inside only.
def test_wheel_inside_an_open_portal(portal):
    portal.choose(520, 420, "Open in place")
    portal.wait_for(lambda: projection(portal).get("open"), "the open portal")
    outside = portal.colour(60, 60)
    portal.wheel(600, 480, -2)
    portal.wait_for(lambda: projection(portal)["zoom"] < 1.0, "the inner zoom")
    assert portal.colour(60, 60) == outside


# Dragging inside pans the inside; the frame stays.
def test_drag_inside_an_open_portal(portal):
    portal.choose(520, 420, "Open in place")
    portal.drag((600, 480), (560, 470))
    portal.wait_for(lambda: round(projection(portal)["pan_x"]) == -40, "the inner pan")
    assert portal.saved()["portals"][0]["x"] == 500
