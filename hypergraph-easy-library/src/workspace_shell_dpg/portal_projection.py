# Pure helpers for normalizing, reading, and laying out portal open-in-place projection state.

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from workspace_shell_dpg.navigation import portal_target_path_value, resolve_portal_target_folder


# Return a fresh default projection state with an identity camera.
def default_portal_projection(open: bool = True) -> dict[str, Any]:
    # Start from a closed or open state while keeping the camera at its origin and default zoom.
    return {"open": bool(open), "pan_x": 0.0, "pan_y": 0.0, "zoom": 1.0}


# Read a finite float from an arbitrary value or return a fallback when it is unusable.
def _finite_float(value: Any, fallback: float) -> float:
    # Reject values that cannot become a finite number so malformed state stays safe.
    try:
        number = float(value)
    except (TypeError, ValueError):
        return fallback
    if not math.isfinite(number):
        return fallback
    return number


# Normalize any projection value into a safe dictionary with finite camera values.
def normalized_portal_projection(value: Any, *, default_open: bool = False) -> dict[str, Any]:
    # Treat missing or malformed projection containers as defaults instead of crashing.
    if not isinstance(value, dict):
        return default_portal_projection(open=default_open)
    # Read the open flag from the projection when present, otherwise use the requested default.
    open_value = value["open"] if "open" in value else default_open
    # Read camera values defensively and clamp zoom into a sensible visible range.
    pan_x = _finite_float(value.get("pan_x"), 0.0)
    pan_y = _finite_float(value.get("pan_y"), 0.0)
    zoom = _finite_float(value.get("zoom"), 1.0)
    zoom = min(5.0, max(0.2, zoom))
    # Return a plain JSON-friendly projection dictionary.
    return {"open": bool(open_value), "pan_x": pan_x, "pan_y": pan_y, "zoom": zoom}


# Read the portal metadata mapping from a card or portal dictionary without crashing.
def _portal_mapping(card_or_portal: Any) -> dict[str, Any]:
    # Accept a scene card-like object by reading its portal field, or accept a mapping directly.
    if hasattr(card_or_portal, "portal"):
        portal = getattr(card_or_portal, "portal")
    else:
        portal = card_or_portal
    # Fall back to an empty mapping for missing or malformed metadata.
    if not isinstance(portal, dict):
        return {}
    return portal


# Return the normalized projection state stored on a portal card or mapping.
def get_portal_projection(card_or_portal: Any) -> dict[str, Any]:
    # Read view state defensively because portal metadata may be missing or malformed.
    portal = _portal_mapping(card_or_portal)
    view_state = portal.get("view_state")
    # Missing or invalid view state means the projection is closed by default.
    if not isinstance(view_state, dict):
        return normalized_portal_projection(None, default_open=False)
    # Normalize the nested projection so callers always get safe camera values.
    return normalized_portal_projection(view_state.get("projection"), default_open=False)


# Report whether the portal projection is currently open.
def is_portal_projection_open(card_or_portal: Any) -> bool:
    # Derive openness from the normalized projection state.
    return bool(get_portal_projection(card_or_portal).get("open", False))


# Compute the inner content rectangle inside a portal frame in world space.
def portal_inner_rect(card_x: float, card_y: float, card_w: float, card_h: float) -> tuple[float, float, float, float]:
    # Inset the frame to leave room for the border, header label, and status hints.
    left = 8.0
    right = 8.0
    top = 28.0
    bottom = 18.0
    # Clamp the available size so tiny portals never produce negative inner dimensions.
    inner_w = max(0.0, float(card_w) - left - right)
    inner_h = max(0.0, float(card_h) - top - bottom)
    # Return the inset rectangle in the same world-space coordinates as the portal card.
    return (float(card_x) + left, float(card_y) + top, inner_w, inner_h)


# Resolve the folder that an open projection should load, or None when no path target is set.
def resolve_projection_folder(canvas_folder: str | Path, portal: Any) -> Path | None:
    # Read portal metadata defensively so card-like objects and mappings normalize the same way.
    portal_map = _portal_mapping(portal)
    # Read the path target defensively and resolve it relative to the current canvas folder.
    target_path = portal_target_path_value(portal_map)
    if target_path is None:
        return None
    # Reuse the same path resolution rules as portal navigation.
    return resolve_portal_target_folder(canvas_folder, target_path)


# Intersect two screen-space rectangles and return the overlap, or None when they do not overlap.
def intersect_screen_rects(
    a: tuple[float, float, float, float],
    b: tuple[float, float, float, float],
) -> tuple[float, float, float, float] | None:
    # Compute the overlapping bounds from the max of left/top edges and min of right/bottom edges.
    left = max(float(a[0]), float(b[0]))
    top = max(float(a[1]), float(b[1]))
    right = min(float(a[2]), float(b[2]))
    bottom = min(float(a[3]), float(b[3]))
    # Return None for empty or edge-touching intersections so clipped drawing is skipped.
    if right <= left or bottom <= top:
        return None
    # Return the overlapping rectangle in screen coordinates.
    return (left, top, right, bottom)


# Map a projected-scene world point into screen space using the portal inner origin and local camera.
def projected_world_to_screen(
    world_x: float,
    world_y: float,
    *,
    inner_origin_x: float,
    inner_origin_y: float,
    pan_x: float,
    pan_y: float,
    zoom: float,
) -> tuple[float, float]:
    # Anchor projected world coordinates at the portal inner origin, then apply local pan and zoom.
    sx = float(inner_origin_x) + float(world_x) * float(zoom) + float(pan_x)
    sy = float(inner_origin_y) + float(world_y) * float(zoom) + float(pan_y)
    return (sx, sy)
