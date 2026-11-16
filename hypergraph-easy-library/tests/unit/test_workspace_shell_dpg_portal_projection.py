# Tests for portal projection state normalization and pure geometry helpers.

from __future__ import annotations

import math
from pathlib import Path

from workspace_shell_dpg.portal_projection import (
    default_portal_projection,
    get_portal_projection,
    intersect_screen_rects,
    is_portal_projection_open,
    normalized_portal_projection,
    point_in_screen_rect,
    portal_inner_rect,
    projected_world_to_screen,
    resolve_projection_folder,
    zoom_portal_camera_around_point,
)
from workspace_shell_dpg.scene import SceneCard


# Build a portal card with optional portal metadata for projection tests.
def _portal_card(portal=None) -> SceneCard:
    return SceneCard(
        "portal:p1",
        10,
        20,
        240,
        180,
        label="Portal",
        kind="portal",
        representation_id="portal_frame",
        portal=portal,
        source_path=None,
    )


# Default projection should describe an open view with identity camera.
def test_default_portal_projection_is_open_identity_camera():
    assert default_portal_projection() == {"open": True, "pan_x": 0.0, "pan_y": 0.0, "zoom": 1.0}
    assert default_portal_projection(open=False) == {"open": False, "pan_x": 0.0, "pan_y": 0.0, "zoom": 1.0}


# Missing or invalid projection values should normalize to safe defaults.
def test_normalized_portal_projection_handles_missing_and_invalid_values():
    assert normalized_portal_projection(None, default_open=False) == {
        "open": False,
        "pan_x": 0.0,
        "pan_y": 0.0,
        "zoom": 1.0,
    }
    assert normalized_portal_projection({"open": "yes", "pan_x": "bad", "pan_y": None, "zoom": "x"}) == {
        "open": True,
        "pan_x": 0.0,
        "pan_y": 0.0,
        "zoom": 1.0,
    }
    assert normalized_portal_projection("not-a-dict", default_open=True)["open"] is True
    # An explicit closed flag should be preserved even when the default is open.
    assert normalized_portal_projection({"open": False}, default_open=True)["open"] is False


# Non-finite and out-of-range zoom values should be clamped to safe bounds.
def test_normalized_portal_projection_clamps_zoom_and_rejects_non_finite_pan_zoom():
    low = normalized_portal_projection({"open": True, "zoom": 0.01})
    high = normalized_portal_projection({"open": True, "zoom": 99})
    nan_zoom = normalized_portal_projection({"open": True, "zoom": math.nan, "pan_x": math.inf, "pan_y": -math.inf})

    assert low["zoom"] == 0.2
    assert high["zoom"] == 5.0
    assert nan_zoom == {"open": True, "pan_x": 0.0, "pan_y": 0.0, "zoom": 1.0}


# Accessors should read projection state defensively from cards and portal mappings.
def test_get_portal_projection_and_open_state_for_various_shapes():
    open_card = _portal_card(
        {"target": {"path": "child"}, "view_state": {"projection": {"open": True, "pan_x": 5, "pan_y": -3, "zoom": 2}}}
    )
    closed_card = _portal_card({"view_state": {"projection": {"open": False, "pan_x": 1, "pan_y": 2, "zoom": 1.5}}})
    missing_view_state = _portal_card({"target": {"path": "child"}})
    malformed = _portal_card({"view_state": "bad", "target": {"path": "child"}})
    malformed_projection = _portal_card({"view_state": {"projection": [1, 2, 3]}})

    assert get_portal_projection(open_card) == {"open": True, "pan_x": 5.0, "pan_y": -3.0, "zoom": 2.0}
    assert is_portal_projection_open(open_card) is True
    assert get_portal_projection(closed_card) == {"open": False, "pan_x": 1.0, "pan_y": 2.0, "zoom": 1.5}
    assert is_portal_projection_open(closed_card) is False
    assert get_portal_projection(missing_view_state) == {"open": False, "pan_x": 0.0, "pan_y": 0.0, "zoom": 1.0}
    assert is_portal_projection_open(missing_view_state) is False
    assert get_portal_projection(malformed) == {"open": False, "pan_x": 0.0, "pan_y": 0.0, "zoom": 1.0}
    assert is_portal_projection_open(malformed_projection) is False

    # Accept a raw portal mapping as well as a card.
    assert is_portal_projection_open({"view_state": {"projection": {"open": 1}}}) is True


# The inner content rect should stay inside the portal frame with a positive size.
def test_portal_inner_rect_is_inset_and_non_negative_for_normal_sizes():
    ix, iy, iw, ih = portal_inner_rect(100.0, 50.0, 300.0, 220.0)

    assert ix > 100.0
    assert iy > 50.0
    assert ix + iw < 400.0
    assert iy + ih < 270.0
    assert iw > 0.0
    assert ih > 0.0


# Very small portals should never produce a negative inner content size.
def test_portal_inner_rect_never_returns_negative_size():
    ix, iy, iw, ih = portal_inner_rect(0.0, 0.0, 10.0, 10.0)

    assert ix >= 0.0
    assert iy >= 0.0
    assert iw >= 0.0
    assert ih >= 0.0


# Intersecting screen rectangles should return the overlapping area or None when disjoint.
def test_intersect_screen_rects_returns_overlap_and_none_for_disjoint():
    assert intersect_screen_rects((0.0, 0.0, 100.0, 80.0), (20.0, 10.0, 120.0, 90.0)) == (20.0, 10.0, 100.0, 80.0)
    assert intersect_screen_rects((0.0, 0.0, 50.0, 50.0), (50.0, 0.0, 80.0, 40.0)) is None
    assert intersect_screen_rects((10.0, 10.0, 20.0, 20.0), (0.0, 0.0, 5.0, 5.0)) is None


# Projected world coordinates should map into screen space anchored at the inner origin with local pan and zoom.
def test_projected_world_to_screen_uses_inner_origin_and_local_camera():
    # World point (10, 5) in a projected scene at inner origin (100, 200), pan (8, -4), zoom 2.
    sx, sy = projected_world_to_screen(10.0, 5.0, inner_origin_x=100.0, inner_origin_y=200.0, pan_x=8.0, pan_y=-4.0, zoom=2.0)

    assert sx == 128.0
    assert sy == 206.0


# Projection folder resolution should only succeed for string path targets.
def test_resolve_projection_folder_returns_path_for_target_and_none_for_stub_or_missing(tmp_path: Path):
    canvas_folder = tmp_path / "canvas"
    canvas_folder.mkdir()
    target = canvas_folder / "child"
    target.mkdir()

    path_portal = {"target": {"path": "child", "kind": "folder_canvas"}}
    stub_portal = {"target": {"canvas_id": "stub", "kind": "placeholder"}}
    missing_target = {"view_state": {}}

    assert resolve_projection_folder(canvas_folder, path_portal) == target.resolve()
    assert resolve_projection_folder(canvas_folder, stub_portal) is None
    assert resolve_projection_folder(canvas_folder, missing_target) is None
    assert resolve_projection_folder(canvas_folder, None) is None


# Points inside the inner screen rect should be detected, excluding points on the far edge.
def test_point_in_screen_rect_detects_inside_points():
    rect = (10.0, 20.0, 110.0, 70.0)

    assert point_in_screen_rect(10.0, 20.0, rect) is True
    assert point_in_screen_rect(50.0, 40.0, rect) is True
    assert point_in_screen_rect(110.0, 40.0, rect) is False
    assert point_in_screen_rect(50.0, 70.0, rect) is False
    assert point_in_screen_rect(9.0, 40.0, rect) is False


# Zooming the portal camera around a cursor should keep that projected point fixed in screen space.
def test_zoom_portal_camera_around_point_keeps_cursor_world_point_fixed():
    pan_x, pan_y, zoom = 8.0, -4.0, 2.0
    inner_origin_x, inner_origin_y = 100.0, 200.0
    cursor_x, cursor_y = 128.0, 206.0

    new_pan_x, new_pan_y, new_zoom = zoom_portal_camera_around_point(
        pan_x,
        pan_y,
        zoom,
        cursor_x=cursor_x,
        cursor_y=cursor_y,
        inner_origin_x=inner_origin_x,
        inner_origin_y=inner_origin_y,
        factor=1.25,
    )

    before = ((cursor_x - inner_origin_x - pan_x) / zoom, (cursor_y - inner_origin_y - pan_y) / zoom)
    after = ((cursor_x - inner_origin_x - new_pan_x) / new_zoom, (cursor_y - inner_origin_y - new_pan_y) / new_zoom)

    assert math.isclose(new_zoom, 2.5)
    assert math.isclose(before[0], after[0])
    assert math.isclose(before[1], after[1])


# Zooming the portal camera should clamp the resulting zoom to the allowed bounds.
def test_zoom_portal_camera_around_point_clamps_zoom_bounds():
    _, _, zoom_low = zoom_portal_camera_around_point(
        0.0,
        0.0,
        0.2,
        cursor_x=50.0,
        cursor_y=50.0,
        inner_origin_x=10.0,
        inner_origin_y=10.0,
        factor=0.5,
    )
    _, _, zoom_high = zoom_portal_camera_around_point(
        0.0,
        0.0,
        5.0,
        cursor_x=50.0,
        cursor_y=50.0,
        inner_origin_x=10.0,
        inner_origin_y=10.0,
        factor=2.0,
    )

    assert zoom_low == 0.2
    assert zoom_high == 5.0
