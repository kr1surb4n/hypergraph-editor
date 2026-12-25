# DearPyGUI drawlist adapter that renders the scene and routes input through commands.

from __future__ import annotations

import math
import os
import uuid
from pathlib import Path

import dearpygui.dearpygui as dpg

from workspace_shell_dpg.entry import resolve_folder
from workspace_core.commands import Command, CommandScope
from workspace_core.dispatcher import Dispatcher
from workspace_core.history import History
from workspace_core.representations import ActionDescriptor
from workspace_shell_dpg.camera import Camera
from workspace_shell_dpg.canvas_state import ShellCanvasData
from workspace_shell_dpg.folder_scene import build_folder_scene
from workspace_shell_dpg.gestures import DragGesture, ResizeGesture
from workspace_shell_dpg.hittest import hit_test, hit_test_resize_handle, select_only
from workspace_shell_dpg.image_preview import cover_uv, decode_image_for_card, image_fallback_lines
from workspace_shell_dpg.menu import (
    DEFAULT_NOTE_H,
    DEFAULT_NOTE_W,
    NOTE_PLACEHOLDER,
    add_note_command,
    build_canvas_menu,
    build_context_menu,
    set_portal_projection_command,
    set_portal_target_command,
)
from workspace_shell_dpg.navigation import breadcrumb_label, portal_target_path_value, resolve_portal_target_folder
from workspace_shell_dpg.persistence import (
    is_portal_card,
    load_shell_canvas,
    portal_card_to_record,
    save_shell_canvas,
)
from workspace_shell_dpg.portal_projection import (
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
from workspace_shell_dpg.preview import (
    DEFAULT_PREVIEW_MAX_BYTES,
    DEFAULT_PREVIEW_MAX_LINES,
    cached_preview_lines_for_card,
)
from workspace_shell_dpg.properties import properties_lines_for_card
from workspace_shell_dpg.representation_defaults import default_registry
from workspace_shell_dpg.scene import Scene, SceneCard, portal_hint_lines, portal_target_display_text, portal_target_path
from workspace_shell_dpg.text_layout import layout_note_text, load_note_font

# Smallest world-space size a card may be resized to, enforced again when the command is applied.
MIN_CARD_W = 120.0
MIN_CARD_H = 80.0

# Font size used to draw and measure note text so wrapping and rendering stay consistent.
NOTE_FONT_SIZE = 14

# Padding inside a card used when laying out wrapped note text.
NOTE_PADDING = 8

# Texture registry tag that owns uploaded image textures for the session.
IMAGE_TEXTURE_REGISTRY_TAG = "image_texture_registry"

# Cached Pillow font used for measuring and laying out note text.
_NOTE_FONT = None


# Return the cached note font, loading it once so repeated redraws do not reload it.
def _note_font():
    global _NOTE_FONT
    if _NOTE_FONT is None:
        _NOTE_FONT = load_note_font(NOTE_FONT_SIZE)
    return _NOTE_FONT


# Build the file version cache key for a source image, or None when the file cannot be read.
def _image_cache_key(folder: Path, source_path: str | None) -> tuple[str, int, int] | None:
    # Resolve the source path inside the opened folder so cache identity matches the rendered file.
    if not source_path:
        return None
    try:
        resolved = (folder / source_path).resolve()
        st = resolved.stat()
    except OSError:
        # Missing or unreadable files cannot be keyed, so the caller must render a fallback.
        return None
    # Include path, mtime, and size so changed files reload while unchanged files reuse textures.
    return (str(resolved), st.st_mtime_ns, st.st_size)


# Remove one cached image texture entry and delete its uploaded texture item when present.
def _delete_image_texture_entry(image_cache: dict, key: tuple[str, int, int]) -> None:
    textures = image_cache.get("textures", {})
    entry = textures.pop(key, None)
    if not entry:
        return
    tag = entry.get("tag")
    # Delete the old texture item so superseded uploads do not leak in the session registry.
    if tag and dpg.does_item_exist(tag):
        dpg.delete_item(tag)


# Return the cached texture and image size for a card, decoding and uploading on a cache miss or change.
def _ensure_image_texture(
    image_cache: dict,
    folder: Path,
    card: SceneCard,
) -> tuple[str | None, int | None, int | None, str | None]:
    textures = image_cache.setdefault("textures", {})
    placement_keys = image_cache.setdefault("placement_keys", {})
    key = _image_cache_key(folder, card.source_path)
    old_key = placement_keys.get(card.placement_id)

    # Drop a previously uploaded texture when this card now points at a different file version.
    if old_key is not None and old_key != key:
        old_entry = textures.get(old_key)
        if old_entry is not None:
            old_entry["refs"] = max(0, int(old_entry.get("refs", 1)) - 1)
            # Delete the superseded texture once no card in the session still uses it.
            if old_entry["refs"] == 0:
                _delete_image_texture_entry(image_cache, old_key)
        placement_keys.pop(card.placement_id, None)

    # Report a read fallback when the source file has no usable version key.
    if key is None:
        return None, None, None, "Cannot read file"

    # Reuse an already uploaded texture for the same file version without re-decoding on resize or zoom.
    entry = textures.get(key)
    if entry and dpg.does_item_exist(entry.get("tag", "")):
        if old_key != key:
            entry["refs"] = int(entry.get("refs", 0)) + 1
            placement_keys[card.placement_id] = key
        return entry["tag"], entry["w"], entry["h"], None

    # Decode pixels only when the file version is not already cached as an uploaded texture.
    rgba, w, h, reason = decode_image_for_card(folder, card.source_path, card.kind or "file")
    if rgba is None or w is None or h is None:
        # Clear any stale texture state for this key so failed decodes do not reuse bad uploads.
        _delete_image_texture_entry(image_cache, key)
        placement_keys.pop(card.placement_id, None)
        return None, None, None, reason or "Decode error"

    # Upload decoded pixels as a static texture owned by the session image registry.
    tag = f"img_tex_{uuid.uuid4().hex}"
    dpg.add_static_texture(
        w,
        h,
        default_value=rgba,
        parent=IMAGE_TEXTURE_REGISTRY_TAG,
        tag=tag,
    )
    textures[key] = {"tag": tag, "w": w, "h": h, "refs": 1}
    placement_keys[card.placement_id] = key
    return tag, w, h, None


# Draw wrapped fallback message lines inside a card using the same text layout as notes and previews.
def _draw_card_text_lines(drawlist: str, font, x1: float, y1: float, w: float, h: float, zoom: float, text: str) -> None:
    # Lay out text in screen pixels so wrapping and clipping follow the card size at the current zoom.
    pad = NOTE_PADDING * zoom
    inner_w = max(1, int((w * zoom) - 2 * pad))
    inner_h = max(1, int((h * zoom) - 2 * pad))
    wrapped = layout_note_text(text, inner_w, inner_h, font, line_spacing=4)
    line_y = y1 + pad
    # Draw each wrapped line; layout already clips to the available height.
    for line in wrapped:
        dpg.draw_text((x1 + pad, line_y), line, color=(240, 240, 240, 255), size=NOTE_FONT_SIZE, parent=drawlist)
        # Advance by the drawn line height plus spacing in screen pixels.
        line_y += NOTE_FONT_SIZE + 4


# Decide whether a card should be drawn as a virtual note with wrapped body text.
def _is_note_card(card: SceneCard) -> bool:
    return card.representation_id == "virtual_note" or (card.kind == "note" and not card.source_path)


# Build a new durable note id that cannot collide with file-backed ids.
def _new_note_id() -> str:
    return f"note:{uuid.uuid4().hex}"


# Read a numeric payload field as a finite float, or None when it is missing or malformed.
def _payload_number(payload: dict, key: str) -> float | None:
    raw = payload.get(key)
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    # Reject NaN and infinity so a malformed size can never reach the scene.
    if not math.isfinite(value):
        return None
    return value


class SceneState:
    # Apply committed move commands to scene cards for the shell's session state.
    def __init__(self, scene: Scene):
        self.scene = scene

    # Report that shared data writes are allowed for this simple shell state.
    def can_write_shared_data(self, command):
        return True

    # Apply a supported command to the scene and report whether it was handled.
    def _apply_command(self, command) -> bool:
        if command.name == "move_placement":
            payload = command.payload or {}
            card = self.scene.card_by_id(payload["placement_id"])
            card.x += float(payload.get("dx", 0))
            card.y += float(payload.get("dy", 0))
            return True
        if command.name == "add_note":
            payload = command.payload or {}
            placement_id = payload.get("placement_id")
            # A new note needs a unique stable id so later edits and resizes can find it.
            if not placement_id or self.scene.find_card(placement_id) is not None:
                return False
            x = _payload_number(payload, "x")
            y = _payload_number(payload, "y")
            w = _payload_number(payload, "w")
            h = _payload_number(payload, "h")
            # Validate the whole geometry before appending so a bad payload never half-creates a card.
            if x is None or y is None or w is None or h is None:
                return False
            source_path = payload.get("source_path")
            note_text = payload.get("note_text")
            card = SceneCard(
                placement_id=str(placement_id),
                x=x,
                y=y,
                w=max(w, MIN_CARD_W),
                h=max(h, MIN_CARD_H),
                label=str(payload.get("label") or ""),
                kind=str(payload.get("kind") or "note"),
                representation_id=str(payload.get("representation_id") or "virtual_note"),
                # Virtual notes are durable by default; only an explicit helper flag makes one ephemeral.
                ephemeral=bool(payload.get("ephemeral", False)),
                note_text="" if note_text is None else str(note_text),
                source_path=None if source_path is None else str(source_path),
            )
            self.scene.cards.append(card)
            return True
        if command.name == "add_portal":
            payload = command.payload or {}
            placement_id = payload.get("placement_id")
            # A new portal needs a unique stable id so later moves and resizes can find it.
            if not placement_id or self.scene.find_card(placement_id) is not None:
                return False
            x = _payload_number(payload, "x")
            y = _payload_number(payload, "y")
            w = _payload_number(payload, "w")
            h = _payload_number(payload, "h")
            # Validate the whole geometry before appending so a bad payload never half-creates a card.
            if x is None or y is None or w is None or h is None:
                return False
            portal = payload.get("portal")
            # Fall back to safe portal metadata defaults when the payload omits them.
            if not isinstance(portal, dict):
                portal = {
                    "target": {"canvas_id": "stub", "kind": "placeholder"},
                    "mode": "open_in_place",
                    "mutability": "read_only_linked",
                    "view_state": {},
                    "extensions": {},
                }
            card = SceneCard(
                placement_id=str(placement_id),
                x=x,
                y=y,
                w=max(w, MIN_CARD_W),
                h=max(h, MIN_CARD_H),
                label=str(payload.get("label") or "Portal"),
                kind="portal",
                representation_id=str(payload.get("representation_id") or "portal_frame"),
                ephemeral=False,
                source_path=None,
                note_text="",
                portal=portal,
            )
            self.scene.cards.append(card)
            return True
        if command.name == "set_note_text":
            payload = command.payload or {}
            placement_id = payload.get("placement_id")
            # Require both a target card and a note body before touching the scene.
            if placement_id is None or "note_text" not in payload:
                return False
            card = self.scene.find_card(placement_id)
            # Leave the scene untouched when the target placement is not on the canvas.
            if card is None:
                return False
            note_text = payload.get("note_text")
            card.note_text = "" if note_text is None else str(note_text)
            return True
        if command.name == "resize_placement":
            payload = command.payload or {}
            placement_id = payload.get("placement_id")
            w = _payload_number(payload, "w")
            h = _payload_number(payload, "h")
            # Require a target and valid dimensions before looking the card up.
            if placement_id is None or w is None or h is None:
                return False
            card = self.scene.find_card(placement_id)
            # Leave the scene untouched when the target placement is not on the canvas.
            if card is None:
                return False
            card.w = max(w, MIN_CARD_W)
            card.h = max(h, MIN_CARD_H)
            return True
        if command.name == "set_representation":
            payload = command.payload or {}
            placement_id = payload.get("placement_id")
            representation_id = payload.get("representation_id")
            # Leave the scene untouched when the payload does not name both a card and a representation.
            if placement_id is None or representation_id is None:
                return False
            card = self.scene.find_card(placement_id)
            # Leave the scene untouched when the target placement is not on the canvas.
            if card is None:
                return False
            card.representation_id = str(representation_id)
            return True
        if command.name == "set_portal_target":
            payload = command.payload or {}
            placement_id = payload.get("placement_id")
            # Require a target card and a path field before changing portal metadata.
            if placement_id is None or "path" not in payload:
                return False
            card = self.scene.find_card(placement_id)
            # Leave the scene untouched when the target placement is not a portal card on the canvas.
            if card is None or card.kind != "portal":
                return False
            # Work on a copy of the portal metadata so other keys stay intact.
            portal = dict(card.portal) if isinstance(card.portal, dict) else {}
            raw_path = payload.get("path")
            trimmed = raw_path.strip() if isinstance(raw_path, str) else str(raw_path or "").strip()
            # Clear the destination to a stub when the chosen path is empty; otherwise store the relative path.
            if trimmed == "":
                portal["target"] = {"canvas_id": "stub", "kind": "placeholder"}
            else:
                portal["target"] = {"path": trimmed, "kind": "folder_canvas"}
            card.portal = portal
            return True
        if command.name == "set_portal_projection":
            payload = command.payload or {}
            placement_id = payload.get("placement_id")
            # Require a target card and at least one projection field before changing state.
            if placement_id is None:
                return False
            has_projection_field = any(key in payload for key in ("open", "pan_x", "pan_y", "zoom"))
            if not has_projection_field:
                return False
            card = self.scene.find_card(placement_id)
            # Leave the scene untouched when the target placement is not a portal card on the canvas.
            if card is None or card.kind != "portal":
                return False
            # Work on copies of portal metadata and view state so other keys stay intact.
            portal = dict(card.portal) if isinstance(card.portal, dict) else {}
            view_state = dict(portal.get("view_state")) if isinstance(portal.get("view_state"), dict) else {}
            existing_projection = normalized_portal_projection(view_state.get("projection"), default_open=False)
            merged = dict(existing_projection)
            # Merge only the fields provided by the command so omitted camera/state values are preserved.
            if "open" in payload:
                merged["open"] = bool(payload.get("open"))
            if "pan_x" in payload:
                merged["pan_x"] = payload.get("pan_x")
            if "pan_y" in payload:
                merged["pan_y"] = payload.get("pan_y")
            if "zoom" in payload:
                merged["zoom"] = payload.get("zoom")
            # Normalize the merged projection so opening from missing state gets a safe default camera.
            portal["view_state"] = view_state
            view_state["projection"] = normalized_portal_projection(merged, default_open=existing_projection.get("open", False))
            card.portal = portal
            return True
        return False


# Build a demo scene with a few cards to show on the canvas.
def demo_scene() -> Scene:
    return Scene(
        cards=[
            SceneCard("p1", x=40, y=40, w=180, h=80, label="Card A", kind="note"),
            SceneCard("p2", x=280, y=120, w=180, h=80, label="Card B", kind="note"),
            SceneCard("p3", x=120, y=260, w=220, h=90, label="Card C", kind="note"),
        ]
    )


# Build the startup scene from the opened folder, merging its read-only listing with saved view state.
def initial_scene(folder: Path) -> Scene:
    # Load the saved canvas data and merge only the card scene with the current folder listing.
    loaded = load_shell_canvas(folder)
    # The folder listing supplies real file/folder cards; the saved sidecar restores view state and virtual notes.
    return build_folder_scene(folder, loaded.scene)


# Compute the portal inner content area in screen space for one card.
def _portal_projection_inner_screen_rect(scene: Scene, camera: Camera, card: SceneCard) -> tuple[float, float, float, float] | None:
    # Use the card's effective bounds so transient previews stay aligned with drawn content.
    x, y = scene.effective_position(card.placement_id)
    w, h = scene.effective_size(card.placement_id)
    ix, iy, iw, ih = portal_inner_rect(x, y, w, h)
    # Skip portals whose inner content area is too small to interact with.
    if iw <= 0.0 or ih <= 0.0:
        return None
    sx1, sy1 = camera.world_to_screen(ix, iy)
    sx2, sy2 = camera.world_to_screen(ix + iw, iy + ih)
    # Ignore invalid screen rects that cannot contain a pointer interaction.
    if sx2 <= sx1 or sy2 <= sy1:
        return None
    return (sx1, sy1, sx2, sy2)


# Return the topmost open portal card whose inner projection area contains the screen point.
def _topmost_open_portal_inner_hit(scene: Scene, camera: Camera, screen_x: float, screen_y: float) -> SceneCard | None:
    # Check cards from topmost to bottommost so the visible portal wins inner interactions.
    for card in reversed(scene.cards):
        if not is_portal_card(card) or not is_portal_projection_open(card):
            continue
        inner_rect = _portal_projection_inner_screen_rect(scene, camera, card)
        if inner_rect is not None and point_in_screen_rect(screen_x, screen_y, inner_rect):
            return card
    return None


# Load and cache the projected scene for an open portal, reporting availability and status.
def _load_portal_projection(projection_cache: dict, folder: Path | None, card: SceneCard) -> dict:
    # Reuse cached projection data only when it still matches the current target folder.
    cached = projection_cache.get(card.placement_id) if isinstance(projection_cache, dict) else None
    target_folder = resolve_projection_folder(folder, card) if folder is not None else None
    target_key = str(target_folder) if target_folder is not None else None
    if isinstance(cached, dict) and cached.get("target_key") == target_key:
        return cached

    # Build a fresh projection entry for the current target path and eligibility.
    if folder is None or target_folder is None:
        entry = {"target_key": None, "scene": None, "available": False, "status": "No target"}
    elif not target_folder.is_dir():
        entry = {"target_key": target_key, "scene": None, "available": False, "status": "Target folder not found"}
    else:
        # Load the destination folder canvas read-only so the projection shows its live saved view.
        loaded = load_shell_canvas(target_folder)
        projected_scene = build_folder_scene(target_folder, loaded.scene)
        entry = {"target_key": target_key, "scene": projected_scene, "available": True, "status": ""}

    if isinstance(projection_cache, dict):
        projection_cache[card.placement_id] = entry
    return entry


# Draw one projected card inside a portal inner rect using the portal-local camera and screen clipping.
def _draw_projected_card(
    drawlist: str,
    font,
    card: SceneCard,
    inner_origin_x: float,
    inner_origin_y: float,
    inner_screen_rect: tuple[float, float, float, float],
    pan_x: float,
    pan_y: float,
    zoom: float,
) -> None:
    # Map the projected card bounds into screen space using the portal-local camera.
    px1, py1 = projected_world_to_screen(card.x, card.y, inner_origin_x=inner_origin_x, inner_origin_y=inner_origin_y, pan_x=pan_x, pan_y=pan_y, zoom=zoom)
    px2, py2 = projected_world_to_screen(card.x + card.w, card.y + card.h, inner_origin_x=inner_origin_x, inner_origin_y=inner_origin_y, pan_x=pan_x, pan_y=pan_y, zoom=zoom)
    clipped = intersect_screen_rects((px1, py1, px2, py2), inner_screen_rect)
    # Skip cards that fall completely outside the visible inner projection area.
    if clipped is None:
        return
    cx1, cy1, cx2, cy2 = clipped
    cw = max(0.0, cx2 - cx1)
    ch = max(0.0, cy2 - cy1)
    if cw <= 0.0 or ch <= 0.0:
        return

    # Choose a simple read-only frame color so projected content is visible without implying interactivity.
    if is_portal_card(card):
        fill = (45, 80, 85, 180)
        border = (100, 210, 200, 220)
        text = "\n".join(portal_hint_lines(card))
    elif _is_note_card(card):
        fill = (90, 75, 45, 180)
        border = (210, 170, 90, 220)
        text = card.note_text or NOTE_PLACEHOLDER
    else:
        fill = (55, 60, 70, 180)
        border = (170, 170, 180, 220)
        text = card.label or card.source_path or card.placement_id

    # Draw the clipped frame and wrap text into the clipped area so content stays contained.
    dpg.draw_rectangle((cx1, cy1), (cx2, cy2), color=border, fill=fill, thickness=1, parent=drawlist)
    pad = 4.0
    inner_w = max(1, int(cw - 2 * pad))
    inner_h = max(1, int(ch - 2 * pad))
    wrapped = layout_note_text(text, inner_w, inner_h, font, line_spacing=2)
    line_y = cy1 + pad
    # Draw each wrapped line inside the clipped bounds.
    for line in wrapped:
        if line_y + NOTE_FONT_SIZE > cy2 - pad:
            break
        dpg.draw_text((cx1 + pad, line_y), line, color=(240, 240, 240, 255), size=NOTE_FONT_SIZE, parent=drawlist)
        line_y += NOTE_FONT_SIZE + 2


# Redraw all scene cards onto the drawlist using the current camera transform.
def render(
    scene: Scene,
    camera: Camera,
    drawlist: str,
    folder: Path | None = None,
    preview_cache: dict | None = None,
    image_cache: dict | None = None,
    projection_cache: dict | None = None,
) -> None:
    dpg.delete_item(drawlist, children_only=True)
    font = _note_font()
    if projection_cache is None:
        projection_cache = {}
    for card in scene.cards:
        x, y = scene.effective_position(card.placement_id)
        w, h = scene.effective_size(card.placement_id)
        x1, y1 = camera.world_to_screen(x, y)
        x2, y2 = camera.world_to_screen(x + w, y + h)
        # Draw portal cards with either a live read-only projection, a clear status, or the closed placeholder.
        if is_portal_card(card):
            projection = get_portal_projection(card)
            is_open = bool(projection.get("open", False))
            if card.selected:
                fill = (60, 105, 110, 230)
                border = (255, 220, 120, 255)
            else:
                fill = (45, 80, 85, 230)
                border = (100, 210, 200, 255)
            dpg.draw_rectangle((x1, y1), (x2, y2), color=border, fill=fill, thickness=2, parent=drawlist)

            # Compute the inner content area so projected content and status text stay inside the frame.
            ix, iy, iw, ih = portal_inner_rect(x, y, w, h)
            inner_x1, inner_y1 = camera.world_to_screen(ix, iy)
            inner_x2, inner_y2 = camera.world_to_screen(ix + iw, iy + ih)
            inner_screen_rect = (inner_x1, inner_y1, inner_x2, inner_y2)

            if is_open and iw > 0.0 and ih > 0.0 and inner_x2 > inner_x1 and inner_y2 > inner_y1:
                loaded_projection = _load_portal_projection(projection_cache, folder, card)
                # Draw the projected folder contents clipped into the inner area when available.
                if loaded_projection.get("available") and isinstance(loaded_projection.get("scene"), Scene):
                    projected_scene: Scene = loaded_projection["scene"]
                    for projected_card in projected_scene.cards:
                        _draw_projected_card(
                            drawlist,
                            font,
                            projected_card,
                            inner_x1,
                            inner_y1,
                            inner_screen_rect,
                            float(projection.get("pan_x", 0.0)),
                            float(projection.get("pan_y", 0.0)),
                            float(projection.get("zoom", 1.0)),
                        )
                else:
                    # Show a clear in-frame status when the open projection cannot be rendered.
                    status = str(loaded_projection.get("status") or "Cannot open projection")
                    _draw_card_text_lines(drawlist, font, inner_x1, inner_y1, iw, ih, camera.zoom, status)
            else:
                # Keep the existing placeholder hints for closed portals.
                hint_text = "\n".join(portal_hint_lines(card))
                _draw_card_text_lines(drawlist, font, x1, y1, w, h, camera.zoom, hint_text)
            continue

        # Choose frame colors for regular cards or canvas-only virtual note helpers.
        if _is_note_card(card):
            # Draw virtual notes with a warm amber frame so saved canvas notes stand out.
            if card.selected:
                fill = (120, 95, 55, 230)
                border = (255, 220, 120, 255)
            else:
                fill = (90, 75, 45, 230)
                border = (210, 170, 90, 255)
        else:
            # Keep folder-backed and other regular cards in the neutral frame style.
            fill = (70, 120, 180, 220) if card.selected else (55, 60, 70, 230)
            border = (255, 220, 120, 255) if card.selected else (180, 180, 190, 255)
        dpg.draw_rectangle((x1, y1), (x2, y2), color=border, fill=fill, thickness=2, parent=drawlist)

        # Draw image cards from the cached texture or show a clear fallback when the image is unavailable.
        if card.representation_id == "image" and folder is not None and image_cache is not None:
            tag, iw_tex, ih_tex, reason = _ensure_image_texture(image_cache, folder, card)
            target_w = x2 - x1
            target_h = y2 - y1
            uv = None
            # Compute cover UVs from the current draw rect so resize and zoom reflow without re-decoding.
            if tag is not None and iw_tex is not None and ih_tex is not None and target_w > 0 and target_h > 0:
                uv = cover_uv(iw_tex, ih_tex, target_w, target_h)
            if tag is not None and uv is not None:
                dpg.draw_image(tag, (x1, y1), (x2, y2), uv_min=(uv[0], uv[1]), uv_max=(uv[2], uv[3]), parent=drawlist)
            else:
                fallback_text = "\n".join(image_fallback_lines(reason))
                _draw_card_text_lines(drawlist, font, x1, y1, w, h, camera.zoom, fallback_text)
        # Draw preview cards as wrapped, clipped content lines read through the capped preview cache.
        elif card.representation_id == "preview" and folder is not None and preview_cache is not None:
            # Resolve and cache preview text by file identity so unchanged files are not reread on redraw.
            lines = cached_preview_lines_for_card(
                preview_cache,
                folder,
                card.source_path,
                card.kind,
                max_bytes=DEFAULT_PREVIEW_MAX_BYTES,
                max_lines=DEFAULT_PREVIEW_MAX_LINES,
            )
            text = "\n".join(lines) if lines else ""
            _draw_card_text_lines(drawlist, font, x1, y1, w, h, camera.zoom, text)
        # Draw properties cards as wrapped, clipped metadata lines for the friendly or raw view.
        elif card.representation_id in ("properties", "properties_raw"):
            # Show a clear fallback when there is no opened folder to resolve source paths against.
            if folder is None:
                lines = ["Cannot read properties"]
            else:
                # Pick the metadata view mode from the chosen representation id.
                mode = "raw" if card.representation_id == "properties_raw" else "friendly"
                lines = properties_lines_for_card(folder, card.source_path, card.kind, mode=mode)
            text = "\n".join(lines)
            _draw_card_text_lines(drawlist, font, x1, y1, w, h, camera.zoom, text)
        # Draw note content as wrapped, clipped text; draw other cards as a single label line.
        elif _is_note_card(card):
            text = card.note_text or NOTE_PLACEHOLDER
            _draw_card_text_lines(drawlist, font, x1, y1, w, h, camera.zoom, text)
        else:
            label = card.label or card.source_path or card.placement_id
            dpg.draw_text((x1 + 8, y1 + 8), label, color=(240, 240, 240, 255), size=16, parent=drawlist)


# Create and run the DearPyGUI drawlist canvas shell.
def main(cli_arg: str | None = None) -> int:
    # Resolve the canvas folder the shell reads and writes its sidecar into.
    folder = resolve_folder(cli_arg, os.environ, Path.cwd())

    # Load the saved canvas envelope so portals and proxies can round-trip unchanged through this session.
    loaded = load_shell_canvas(folder)
    # Build the startup scene from the opened folder, merging its listing with saved card view state.
    scene = build_folder_scene(folder, loaded.scene)

    camera = Camera()
    history = History()
    # Build the representation registry once for the session so menus and defaults stay stable.
    registry = default_registry()
    dispatcher = Dispatcher(SceneState(scene), history=history)

    state = {
        "drag": None,
        "resize": None,
        "panning": False,
        "pan_start_mouse": (0.0, 0.0),
        "pan_start_cam": (0.0, 0.0),
        # Track a transient portal inner-pan gesture before committing the camera on release.
        "inner_pan": None,
        "menu_tag": "canvas_context_menu",
        "inspect_tag": "inspect_window",
        "edit_tag": "note_edit_window",
        "message_tag": "message_window",
        "breadcrumb_bar_tag": "breadcrumb_bar",
        "folder": folder,
        "registry": registry,
        # Keep the loaded canvas document and unrendered records so saves can write them back unchanged.
        "canvas_doc": loaded.canvas,
        "portals": loaded.portals,
        "proxies": loaded.proxies,
        # Cache preview lines by file identity so unchanged files are not reread on every redraw.
        "preview_cache": {},
        # Cache uploaded image textures by file version for the current session.
        "image_cache": {},
        # Cache projected portal scenes by placement so open projections do not reload every redraw.
        "projection_cache": {},
        # Track the navigation trail so the user can see and jump back through entered canvases.
        "nav": [{"folder": str(folder), "label": breadcrumb_label(folder)}],
    }

    dpg.create_context()
    # Create a texture registry to hold uploaded image textures for image card rendering.
    dpg.add_texture_registry(tag=IMAGE_TEXTURE_REGISTRY_TAG)

    # Redraw the canvas contents after state or view changes.
    def redraw():
        render(
            scene,
            camera,
            "canvas_drawlist",
            state["folder"],
            state["preview_cache"],
            state["image_cache"],
            state.get("projection_cache"),
        )

    # Persist the durable scene into the canvas sidecar after a committed change.
    def persist_now() -> None:
        # Derive portal records from the current scene so create/move/resize writes the live state.
        derived_portals = [
            portal_card_to_record(card)
            for card in scene.durable_cards()
            if is_portal_card(card)
        ]
        # Write the full canvas envelope back with scene-derived portals and round-tripped proxies/canvas.
        save_shell_canvas(
            state["folder"],
            ShellCanvasData(
                canvas=state.get("canvas_doc"),
                scene=scene,
                portals=derived_portals,
                proxies=list(state.get("proxies") or []),
            ),
        )
        # Keep the in-memory portal cache in sync with the saved scene-derived records.
        state["portals"] = derived_portals

    # Show a small message window so navigation problems are visible without crashing.
    def show_message(title: str, message: str) -> None:
        tag = state["message_tag"]
        # Replace any previous message window so only the latest message is shown.
        if dpg.does_item_exist(tag):
            dpg.delete_item(tag)
        with dpg.window(tag=tag, label=title, modal=True, no_close=True, autosize=True, show=False):
            dpg.add_text(message)

            # Close the message window when the user acknowledges it.
            def close_message(_sender, _app_data) -> None:
                if dpg.does_item_exist(tag):
                    dpg.delete_item(tag)

            dpg.add_button(label="OK", callback=close_message)
        # Place and show the message near the cursor so it is easy to notice.
        dpg.set_item_pos(tag, dpg.get_mouse_pos(local=False))
        dpg.configure_item(tag, show=True)

    # Replace the current scene contents while keeping the same scene object for existing references.
    def replace_scene_contents(new_scene: Scene) -> None:
        scene.cards[:] = list(new_scene.cards)
        scene.clear_drag_preview()
        scene.clear_resize_preview()
        # Drop any in-progress portal inner pan when the scene contents are replaced.
        state["inner_pan"] = None

    # Rebuild the breadcrumb bar so it reflects the current navigation trail.
    def render_breadcrumbs() -> None:
        bar_tag = state["breadcrumb_bar_tag"]
        if not dpg.does_item_exist(bar_tag):
            return
        # Clear old breadcrumb buttons before drawing the current trail.
        dpg.delete_item(bar_tag, children_only=True)
        nav = state.get("nav") or []
        # Draw each crumb as a clickable button that jumps to that location in the trail.
        for index, entry in enumerate(nav):
            label = str(entry.get("label") or entry.get("folder") or "")
            is_current = index == len(nav) - 1
            button_tag = f"{bar_tag}_btn_{index}"

            # Jump to the chosen breadcrumb location when clicked.
            def make_jump(i=index):
                def _jump(_sender, _app_data) -> None:
                    go_to_nav_index(i)

                return _jump

            dpg.add_button(label=label, tag=button_tag, callback=make_jump(), parent=bar_tag)
            # Disable the current location so clicking it does not reload unnecessarily.
            if is_current:
                dpg.configure_item(button_tag, enabled=False)
            # Separate crumbs with a simple marker when more locations follow.
            if not is_current:
                dpg.add_text(">", parent=bar_tag)

    # Load and activate a folder canvas, updating scene, state, caches, and breadcrumbs.
    def activate_folder(folder_path: Path) -> None:
        nonlocal dispatcher, history
        loaded_new = load_shell_canvas(folder_path)
        new_scene = build_folder_scene(folder_path, loaded_new.scene)
        replace_scene_contents(new_scene)
        # Reset transient interaction state when switching to another canvas.
        state["drag"] = None
        state["resize"] = None
        state["panning"] = False
        state["inner_pan"] = None
        state["folder"] = folder_path
        state["canvas_doc"] = loaded_new.canvas
        state["portals"] = loaded_new.portals
        state["proxies"] = loaded_new.proxies
        state["preview_cache"] = {}
        state["image_cache"] = {}
        state["projection_cache"] = {}
        # Reset camera and command history for the newly entered canvas.
        camera.pan_x = 0.0
        camera.pan_y = 0.0
        camera.zoom = 1.0
        history = History()
        dispatcher = Dispatcher(SceneState(scene), history=history)
        render_breadcrumbs()
        redraw()

    # Navigate to a folder canvas by pushing it onto the navigation trail.
    def navigate_to_folder(folder_path: Path, label: str) -> None:
        # Persist the current canvas view state before leaving it.
        persist_now()
        nav = list(state.get("nav") or [])
        nav.append({"folder": str(folder_path), "label": label})
        state["nav"] = nav
        activate_folder(folder_path)

    # Jump to a breadcrumb location, discarding later trail entries.
    def go_to_nav_index(index: int) -> None:
        nav = list(state.get("nav") or [])
        # Ignore invalid or redundant jumps that do not change the current location.
        if index < 0 or index >= len(nav) or index == len(nav) - 1:
            return
        # Persist the current canvas view state before moving back in the trail.
        persist_now()
        state["nav"] = nav[: index + 1]
        target_folder = Path(str(state["nav"][-1].get("folder")))
        activate_folder(target_folder)

    # Enter the destination folder canvas referenced by a portal card.
    def enter_portal(card: SceneCard) -> None:
        target_path = portal_target_path_value(card.portal)
        # Show a clear message when the portal does not have a destination to enter.
        if not target_path:
            show_message("Cannot enter portal", "This portal has no target. Use Set target… to choose a destination folder.")
            return
        resolved = resolve_portal_target_folder(state["folder"], target_path)
        # Stay put and explain when the resolved destination is missing or not a folder canvas.
        if not resolved.is_dir():
            show_message("Cannot enter portal", f"Target folder not found: {resolved}")
            return
        # Use the portal label when available so the breadcrumb is recognizable.
        label = card.label or breadcrumb_label(resolved)
        navigate_to_folder(resolved, label)

    # Show a read-only info window for one card, built from that card's fields.
    def show_inspect(card: SceneCard) -> None:
        tag = state["inspect_tag"]
        if dpg.does_item_exist(tag):
            dpg.delete_item(tag)
        with dpg.window(tag=tag, label="Inspect", show=False, no_title_bar=True, autosize=True, modal=False):
            dpg.add_text(f"Placement: {card.placement_id}")
            dpg.add_text(f"Kind: {card.kind or 'n/a'}")
            # File-backed cards show their source path and name so the inspected object is unambiguous.
            if card.source_path:
                dpg.add_text(f"Source path: {card.source_path}")
                dpg.add_text(f"Name: {card.label or card.source_path}")
            dpg.add_text(f"Representation: {card.representation_id}")
            dpg.add_text(f"Position: {card.x}, {card.y}")
            dpg.add_text(f"Size: {card.w} x {card.h}")
            dpg.add_text(f"Label: {card.label or 'n/a'}")
            # Show read-only portal metadata hints so the placeholder target and behavior intent are visible.
            if is_portal_card(card):
                portal = card.portal if isinstance(card.portal, dict) else {}
                dpg.add_text(f"Target: {portal_target_display_text(card)}")
                dpg.add_text(f"Mode: {portal.get('mode', 'open_in_place')}")
                dpg.add_text(f"Mutability: {portal.get('mutability', 'read_only_linked')}")
            if card.note_text:
                dpg.add_text(f"Note: {card.note_text}")

            # Close the info window again with its own button.
            def close_window(_sender, _app_data) -> None:
                dpg.delete_item(tag)

            dpg.add_button(label="Close", callback=close_window)
        # Place and show the inspect window at the cursor so it appears immediately.
        dpg.set_item_pos(tag, dpg.get_mouse_pos(local=False))
        dpg.configure_item(tag, show=True)

    # Show the note editor popup so the user can edit a note's text in place.
    def show_edit_popup(card: SceneCard) -> None:
        tag = state["edit_tag"]
        input_tag = f"{tag}_input"
        if dpg.does_item_exist(tag):
            dpg.delete_item(tag)
        with dpg.window(tag=tag, label="Edit note", modal=True, width=420, height=320, no_close=True, show=False):
            dpg.add_input_text(tag=input_tag, default_value=card.note_text or "", multiline=True, width=-1, height=220)

            # Save the edited text through the dispatcher and close the popup.
            def save_edit(_sender, _app_data) -> None:
                text = dpg.get_value(input_tag)
                cmd = Command(name="set_note_text", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={"placement_id": card.placement_id, "note_text": text})
                result = dispatcher.dispatch(cmd)
                dpg.delete_item(tag)
                # Persist and redraw only when the text change was actually committed.
                if result.ok:
                    persist_now()
                    redraw()

            # Close the popup without changing the note text.
            def cancel_edit(_sender, _app_data) -> None:
                dpg.delete_item(tag)

            with dpg.group(horizontal=True):
                dpg.add_button(label="Save", callback=save_edit)
                dpg.add_button(label="Cancel", callback=cancel_edit)
        # Place and show the editor so the user can type immediately.
        dpg.set_item_pos(tag, dpg.get_mouse_pos(local=False))
        dpg.configure_item(tag, show=True)

    # Show a dialog for setting or clearing a portal placeholder's destination path.
    def show_set_portal_target_dialog(card: SceneCard) -> None:
        tag = "set_portal_target_window"
        input_tag = f"{tag}_input"
        file_dialog_tag = f"{tag}_file_dialog"
        # Remove any previous dialog or file picker so each open starts from the current target.
        for item_tag in (tag, file_dialog_tag):
            if dpg.does_item_exist(item_tag):
                dpg.delete_item(item_tag)

        # Prefill the field with the current path target, or leave it empty when there is no target.
        initial_path = portal_target_path(card) or ""

        # Turn a browsed absolute folder selection into a path relative to the current canvas folder.
        def _relative_to_folder(selected_path: str) -> str:
            return os.path.relpath(selected_path, state["folder"])

        # Fill the path field from the chosen directory and close the file picker.
        def on_browse_selected(_sender, app_data) -> None:
            selections = app_data.get("selections") if isinstance(app_data, dict) else None
            selected = None
            # Prefer the selected entry; fall back to the picker path when selections are unavailable.
            if isinstance(selections, dict) and selections:
                selected = next(iter(selections.values()))
            elif isinstance(app_data, dict):
                selected = app_data.get("file_path_name") or app_data.get("current_path")
            if selected:
                dpg.set_value(input_tag, _relative_to_folder(str(selected)))
            if dpg.does_item_exist(file_dialog_tag):
                dpg.delete_item(file_dialog_tag)

        # Close the file picker without changing the typed path.
        def on_browse_cancel(_sender, _app_data) -> None:
            if dpg.does_item_exist(file_dialog_tag):
                dpg.delete_item(file_dialog_tag)

        # Open a directory picker so the user can browse to a destination folder.
        def open_browse(_sender, _app_data) -> None:
            # Remove any previous picker so each browse starts fresh.
            if dpg.does_item_exist(file_dialog_tag):
                dpg.delete_item(file_dialog_tag)
            dpg.add_file_dialog(
                directory_selector=True,
                show=True,
                callback=on_browse_selected,
                cancel_callback=on_browse_cancel,
                tag=file_dialog_tag,
                width=700,
                height=400,
                default_path=str(state["folder"]),
            )

        # Save the chosen path through the dispatcher and close the dialog.
        def save_target(_sender, _app_data) -> None:
            entered_path = dpg.get_value(input_tag) or ""
            result = dispatcher.dispatch(set_portal_target_command(card.placement_id, entered_path))
            dpg.delete_item(tag)
            # Persist and redraw only when the target change was actually committed.
            if result.ok:
                persist_now()
                redraw()

        # Close the dialog without changing the portal target.
        def cancel_target(_sender, _app_data) -> None:
            dpg.delete_item(tag)

        with dpg.window(tag=tag, label="Set portal target", modal=True, width=520, height=160, no_close=True, show=False):
            dpg.add_input_text(tag=input_tag, default_value=initial_path, width=-1)
            with dpg.group(horizontal=True):
                dpg.add_button(label="Browse", callback=open_browse)
                dpg.add_button(label="OK", callback=save_target)
                dpg.add_button(label="Cancel", callback=cancel_target)
        # Place and show the dialog so the user can edit the target immediately.
        dpg.set_item_pos(tag, dpg.get_mouse_pos(local=False))
        dpg.configure_item(tag, show=True)

    # Hide the context menu window so it does not stay open after an action.
    def close_menu() -> None:
        tag = state["menu_tag"]
        if dpg.does_item_exist(tag):
            dpg.delete_item(tag)

    # Run one menu action for a card, handling inspect and edit intents specially.
    def run_card_action(action: ActionDescriptor, card: SceneCard) -> None:
        # Close the menu first so the chosen action's popup or result is not covered.
        close_menu()
        command = action.build_command()
        # Inspect shows a read-only popup from the card data instead of dispatching a mutation.
        if command.name == "inspect":
            show_inspect(card)
            return
        # Edit note is an intent to open the editor, not a state mutation to dispatch.
        if command.name == "edit_note":
            show_edit_popup(card)
            return
        # Edit portal target is an intent to open the target dialog, not a state mutation to dispatch.
        if command.name == "edit_portal_target":
            show_set_portal_target_dialog(card)
            return
        # Enter portal is an intent to navigate into the portal destination canvas.
        if command.name == "enter_portal":
            enter_portal(card)
            return
        result = dispatcher.dispatch(command)
        # Redraw and persist the scene only when the command actually committed.
        if result.ok:
            persist_now()
            redraw()

    # Run one canvas menu action, creating a note or portal placeholder on success.
    def run_canvas_action(action: ActionDescriptor) -> None:
        # Close the menu first so the chosen action's popup or result is not covered.
        close_menu()
        command = action.build_command()
        result = dispatcher.dispatch(command)
        # After a committed add, select the new note and open the editor immediately.
        if result.ok and command.name == "add_note":
            placement_id = (command.payload or {}).get("placement_id")
            new_card = scene.find_card(placement_id) if placement_id else None
            if new_card is not None:
                select_only(scene, new_card.placement_id)
            persist_now()
            redraw()
            if new_card is not None:
                show_edit_popup(new_card)
            return
        # After a committed add, select the new portal and persist/redraw without opening an editor.
        if result.ok and command.name == "add_portal":
            placement_id = (command.payload or {}).get("placement_id")
            new_card = scene.find_card(placement_id) if placement_id else None
            if new_card is not None:
                select_only(scene, new_card.placement_id)
            persist_now()
            redraw()
            return
        # Persist and redraw for any other committed canvas action.
        if result.ok:
            persist_now()
            redraw()

    # Build a click handler that runs one menu action for one card.
    def action_callback(action: ActionDescriptor, card: SceneCard):
        def callback(_sender, _app_data) -> None:
            run_card_action(action, card)
        return callback

    # Build a click handler that runs one canvas menu action.
    def canvas_action_callback(action: ActionDescriptor):
        def callback(_sender, _app_data) -> None:
            run_canvas_action(action)
        return callback

    # Show the context menu for one card, rendered from the pure menu model.
    def show_menu(card: SceneCard) -> None:
        menu = build_context_menu(target=card, registry=state["registry"])
        tag = state["menu_tag"]
        if dpg.does_item_exist(tag):
            dpg.delete_item(tag)
        with dpg.window(tag=tag, label="Card actions", show=False, no_title_bar=True, autosize=True, modal=False):
            for section in menu.sections:
                dpg.add_text(section.label)
                for item in section.items:
                    if item.items:
                        # A submenu entry renders as its header plus one button per offered representation.
                        dpg.add_text(item.label)
                        for sub_item in item.items:
                            dpg.add_button(label=sub_item.label, enabled=sub_item.enabled, callback=action_callback(sub_item.action, card))
                    else:
                        dpg.add_button(label=item.label, enabled=item.enabled, callback=action_callback(item.action, card))
        # Place and show the menu at the cursor so menu actions can be clicked.
        dpg.set_item_pos(tag, dpg.get_mouse_pos(local=False))
        dpg.configure_item(tag, show=True)

    # Show the empty-canvas menu so the user can create new canvas objects.
    def show_canvas_menu(world_x: float, world_y: float) -> None:
        menu = build_canvas_menu(world_x, world_y)
        tag = state["menu_tag"]
        if dpg.does_item_exist(tag):
            dpg.delete_item(tag)
        with dpg.window(tag=tag, label="Canvas actions", show=False, no_title_bar=True, autosize=True, modal=False):
            for section in menu.sections:
                dpg.add_text(section.label)
                for item in section.items:
                    dpg.add_button(label=item.label, enabled=item.enabled, callback=canvas_action_callback(item.action))
        # Place and show the canvas menu at the cursor so its actions can be clicked.
        dpg.set_item_pos(tag, dpg.get_mouse_pos(local=False))
        dpg.configure_item(tag, show=True)

    # Handle mouse wheel input to zoom the main camera or an open portal's local projection camera.
    def on_wheel(sender, app_data):
        mx, my = dpg.get_drawing_mouse_pos()
        factor = 1.1 if app_data > 0 else 0.9
        inner_hit = _topmost_open_portal_inner_hit(scene, camera, mx, my)
        # Zoom the portal-local camera when the wheel is over open projected content.
        if inner_hit is not None:
            inner_rect = _portal_projection_inner_screen_rect(scene, camera, inner_hit)
            if inner_rect is None:
                return
            projection = get_portal_projection(inner_hit)
            new_pan_x, new_pan_y, new_zoom = zoom_portal_camera_around_point(
                float(projection.get("pan_x", 0.0)),
                float(projection.get("pan_y", 0.0)),
                float(projection.get("zoom", 1.0)),
                cursor_x=mx,
                cursor_y=my,
                inner_origin_x=inner_rect[0],
                inner_origin_y=inner_rect[1],
                factor=factor,
            )
            # Persist the updated portal camera so inner zoom survives saves and reloads.
            result = dispatcher.dispatch(
                set_portal_projection_command(
                    inner_hit.placement_id,
                    open=True,
                    pan_x=new_pan_x,
                    pan_y=new_pan_y,
                    zoom=new_zoom,
                )
            )
            if result.ok:
                persist_now()
                redraw()
            return
        # Fall back to zooming the main canvas camera around the cursor.
        before = camera.screen_to_world(mx, my)
        camera.zoom = max(0.2, min(5.0, camera.zoom * factor))
        after = camera.screen_to_world(mx, my)
        camera.pan_x += (after[0] - before[0]) * camera.zoom
        camera.pan_y += (after[1] - before[1]) * camera.zoom
        redraw()

    # Handle mouse down for selection, resize, drag start, portal inner panning, or context menu.
    def on_mouse_down(sender, app_data):
        button = app_data
        mx, my = dpg.get_drawing_mouse_pos()

        # Close an open context menu when the user clicks outside it.
        menu_tag = state["menu_tag"]
        if dpg.does_item_exist(menu_tag):
            gmx, gmy = dpg.get_mouse_pos(local=False)
            try:
                mx0, my0 = dpg.get_item_pos(menu_tag)
                mw, mh = dpg.get_item_rect_size(menu_tag)
                # Keep the menu open when the click is inside its bounds so button actions still run.
                inside_menu = mx0 <= gmx <= mx0 + mw and my0 <= gmy <= my0 + mh
            except Exception:
                inside_menu = False
            if not inside_menu:
                close_menu()

        if button == 2:
            # Middle-click pans the camera, like dragging on the empty canvas.
            state["panning"] = True
            state["pan_start_mouse"] = (mx, my)
            state["pan_start_cam"] = (camera.pan_x, camera.pan_y)
            return
        if button == 1:
            # Right-click opens the card menu, or the canvas menu when no card is hit.
            hit = hit_test(scene, camera, mx, my)
            select_only(scene, hit)
            if hit is not None:
                show_menu(scene.card_by_id(hit))
            else:
                wx, wy = camera.screen_to_world(mx, my)
                show_canvas_menu(wx, wy)
            redraw()
            return
        if button != 0:
            # Only the left button selects, drags/resizes, pans, or inner-pans; other buttons are ignored.
            return

        # Prefer the resize handle so a corner drag resizes instead of moving or inner-panning the card.
        handle_hit = hit_test_resize_handle(scene, camera, mx, my)
        if handle_hit is not None:
            select_only(scene, handle_hit)
            state["resize"] = ResizeGesture(scene, camera, handle_hit, mx, my, min_w=MIN_CARD_W, min_h=MIN_CARD_H)
            redraw()
            return

        # Pan the portal-local camera when dragging inside an open projected portal's content area.
        inner_hit = _topmost_open_portal_inner_hit(scene, camera, mx, my)
        if inner_hit is not None:
            projection = get_portal_projection(inner_hit)
            state["inner_pan"] = {
                "placement_id": inner_hit.placement_id,
                "start_mouse": (mx, my),
                "start_pan": (float(projection.get("pan_x", 0.0)), float(projection.get("pan_y", 0.0))),
            }
            return

        hit = hit_test(scene, camera, mx, my)
        select_only(scene, hit)
        if hit is not None:
            state["drag"] = DragGesture(scene, camera, hit, mx, my)
        else:
            state["panning"] = True
            state["pan_start_mouse"] = (mx, my)
            state["pan_start_cam"] = (camera.pan_x, camera.pan_y)
        redraw()

    # Handle mouse movement to update panning, inner portal panning, or active drag/resize previews.
    def on_mouse_move(sender, app_data):
        mx, my = dpg.get_drawing_mouse_pos()
        if state["resize"] is not None:
            state["resize"].move(mx, my)
            redraw()
            return
        if state["drag"] is not None:
            state["drag"].move(mx, my)
            redraw()
            return
        inner_pan = state.get("inner_pan")
        # Update the portal-local camera transiently while the inner-pan gesture is active.
        if isinstance(inner_pan, dict):
            card = scene.find_card(str(inner_pan.get("placement_id") or ""))
            if card is not None and is_portal_card(card):
                sx, sy = inner_pan.get("start_mouse", (mx, my))
                start_pan_x, start_pan_y = inner_pan.get("start_pan", (0.0, 0.0))
                portal = dict(card.portal) if isinstance(card.portal, dict) else {}
                view_state = dict(portal.get("view_state")) if isinstance(portal.get("view_state"), dict) else {}
                projection = get_portal_projection(card)
                projection["open"] = True
                projection["pan_x"] = float(start_pan_x) + (mx - float(sx))
                projection["pan_y"] = float(start_pan_y) + (my - float(sy))
                view_state["projection"] = normalized_portal_projection(projection, default_open=True)
                portal["view_state"] = view_state
                card.portal = portal
                redraw()
            return
        if state["panning"]:
            sx, sy = state["pan_start_mouse"]
            cx, cy = state["pan_start_cam"]
            camera.pan_x = cx + (mx - sx)
            camera.pan_y = cy + (my - sy)
            redraw()

    # Handle mouse release to commit drags, resizes, inner portal pans, or stop panning.
    def on_mouse_release(sender, app_data):
        if app_data == 0 and state["resize"] is not None:
            mx, my = dpg.get_drawing_mouse_pos()
            cmd = state["resize"].end(mx, my)
            state["resize"] = None
            if cmd is not None:
                result = dispatcher.dispatch(cmd)
                # Persist the resized card once the resize actually committed.
                if result.ok:
                    persist_now()
            redraw()
            return
        if app_data == 0 and state["drag"] is not None:
            mx, my = dpg.get_drawing_mouse_pos()
            cmd = state["drag"].end(mx, my)
            state["drag"] = None
            if cmd is not None:
                result = dispatcher.dispatch(cmd)
                # Persist the moved card once the drag actually committed.
                if result.ok:
                    persist_now()
            redraw()
            return
        if app_data == 0 and isinstance(state.get("inner_pan"), dict):
            inner_pan = state.get("inner_pan") or {}
            placement_id = str(inner_pan.get("placement_id") or "")
            card = scene.find_card(placement_id)
            state["inner_pan"] = None
            # Persist the final portal-local camera once the inner-pan gesture ends.
            if card is not None and is_portal_card(card):
                projection = get_portal_projection(card)
                result = dispatcher.dispatch(
                    set_portal_projection_command(
                        placement_id,
                        open=True,
                        pan_x=float(projection.get("pan_x", 0.0)),
                        pan_y=float(projection.get("pan_y", 0.0)),
                        zoom=float(projection.get("zoom", 1.0)),
                    )
                )
                if result.ok:
                    persist_now()
            redraw()
            return
        if app_data in (0, 2):
            state["panning"] = False

    with dpg.handler_registry():
        dpg.add_mouse_wheel_handler(callback=on_wheel)
        dpg.add_mouse_click_handler(callback=on_mouse_down)
        dpg.add_mouse_release_handler(callback=on_mouse_release)
        dpg.add_mouse_move_handler(callback=on_mouse_move)

    with dpg.window(tag="main_window", label="Workspace Shell (Drawlist Canvas)", width=1000, height=700):
        # Show navigation breadcrumbs above the canvas so entered locations can be revisited.
        dpg.add_group(horizontal=True, tag=state["breadcrumb_bar_tag"])
        dpg.add_separator()
        dpg.add_drawlist(tag="canvas_drawlist", width=1000, height=700)

    # Keep the drawlist sized to the window content area.
    def on_resize(sender, app_data):
        w = dpg.get_item_width("main_window")
        h = dpg.get_item_height("main_window")
        if w and h:
            # Reserve space for the breadcrumb bar and separator above the canvas.
            dpg.configure_item("canvas_drawlist", width=max(100, w - 16), height=max(100, h - 80))
            redraw()

    with dpg.item_handler_registry(tag="window_resize_handlers"):
        dpg.add_item_resize_handler(callback=on_resize)
    dpg.bind_item_handler_registry("main_window", "window_resize_handlers")

    render_breadcrumbs()
    dpg.create_viewport(title="Workspace Shell DPG", width=1024, height=768)
    dpg.setup_dearpygui()
    redraw()
    dpg.show_viewport()
    dpg.set_primary_window("main_window", True)
    dpg.start_dearpygui()
    dpg.destroy_context()
    return 0
