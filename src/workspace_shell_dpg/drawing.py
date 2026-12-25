# Says what to draw as plain data: boxes, words and pictures. A painter puts them on the window.

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from workspace_shell_dpg.image_preview import image_fallback_lines
from workspace_shell_dpg.portal_projection import get_portal_projection, portal_inner_rect
from workspace_shell_dpg.preview import DEFAULT_PREVIEW_MAX_BYTES, DEFAULT_PREVIEW_MAX_LINES, cached_preview_lines_for_card
from workspace_shell_dpg.properties import properties_lines_for_card
from workspace_shell_dpg.scene import GROUP_PAD, GROUP_TITLE_H, Placed, Scene, SceneCard, portal_target_path, text_scale
from workspace_shell_dpg.session import CanvasSession
from workspace_shell_dpg.text_layout import layout_lines, line_pitch, shorten, text_width

Color = tuple[int, int, int, int]
Rect = tuple[float, float, float, float]

# Letter sizes and spacing on the canvas, before zooming.
TITLE_SIZE = 14.0
BODY_SIZE = 12.0
PAD = 8.0
TITLE_H = 26.0

# Letters smaller than this on screen are left out.
SMALLEST_TEXT = 5.0
# A name is kept at least this big on screen while its card has room for it.
READABLE_NAME = 9.0

# Fill and border for each kind of card.
STYLES: dict[str, tuple[Color, Color]] = {
    "file": ((52, 57, 68, 255), (120, 126, 142, 255)),
    "folder": ((44, 62, 88, 255), (104, 146, 200, 255)),
    "note": ((92, 77, 44, 255), (206, 168, 88, 255)),
    "portal": ((36, 68, 72, 255), (88, 188, 178, 255)),
    "group": ((255, 255, 255, 10), (150, 150, 165, 200)),
}
FOLDED_GROUP: tuple[Color, Color] = ((66, 62, 84, 255), (158, 146, 204, 255))
LINKED: Color = (186, 146, 230, 255)
SELECTED: Color = (255, 216, 110, 255)
BRIGHT: Color = (238, 238, 240, 255)
DIM: Color = (176, 180, 190, 255)
WARN: Color = (240, 170, 120, 255)
INSIDE: Color = (24, 34, 37, 255)


@dataclass(frozen=True)
class Box:
    x1: float
    y1: float
    x2: float
    y2: float
    fill: Color
    border: Color
    thickness: float = 1.0


@dataclass(frozen=True)
class Words:
    x: float
    y: float
    text: str
    size: float
    color: Color


@dataclass(frozen=True)
class Picture:
    # The key names one version of one image file; the path is where to load it from.
    key: object
    path: str
    x1: float
    y1: float
    x2: float
    y2: float
    # Which part of the image to show, or None to fill the box and crop the rest.
    uv: tuple[float, float, float, float] | None = None
    # The visible part of the box when a frame cuts it.
    clip: Rect | None = None


@dataclass(frozen=True)
class View:
    # Where the canvas corner is on screen, how big a unit is, and what part may be drawn on.
    x: float
    y: float
    zoom: float
    clip: Rect

    # Turn canvas bounds into screen bounds.
    def rect(self, x: float, y: float, w: float, h: float) -> Rect:
        left, top = self.x + x * self.zoom, self.y + y * self.zoom
        return (left, top, left + w * self.zoom, top + h * self.zoom)


# Find the common part of two rectangles, or None.
def overlap(a: Rect, b: Rect) -> Rect | None:
    left, top, right, bottom = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    return (left, top, right, bottom) if right > left and bottom > top else None


# Cut a picture to a rectangle and show the matching part of the image.
def cut_picture(picture: Picture, clip: Rect) -> Picture | None:
    seen = overlap((picture.x1, picture.y1, picture.x2, picture.y2), clip)
    if seen is None:
        return None
    u1, v1, u2, v2 = picture.uv or (0.0, 0.0, 1.0, 1.0)
    per_x = (u2 - u1) / (picture.x2 - picture.x1)
    per_y = (v2 - v1) / (picture.y2 - picture.y1)
    uv = (
        u1 + (seen[0] - picture.x1) * per_x,
        v1 + (seen[1] - picture.y1) * per_y,
        u1 + (seen[2] - picture.x1) * per_x,
        v1 + (seen[3] - picture.y1) * per_y,
    )
    return replace(picture, x1=seen[0], y1=seen[1], x2=seen[2], y2=seen[3], uv=uv, clip=None)


class _Pen:
    # Collects shapes for one view and keeps them inside its visible part.
    def __init__(self, ops: list, view: View):
        self.ops = ops
        self.view = view

    # Add a box given in canvas units.
    def box(self, x: float, y: float, w: float, h: float, fill: Color, border: Color, thickness: float = 1.0) -> None:
        seen = overlap(self.view.rect(x, y, w, h), self.view.clip)
        if seen is not None:
            self.ops.append(Box(*seen, fill, border, thickness))

    # Add one line of words given in canvas units, cut at the edges of the visible part.
    def words(self, x: float, y: float, text: str, size: float, color: Color) -> None:
        left, top, _right, _bottom = self.view.rect(x, y, 0, 0)
        size *= self.view.zoom
        clip = self.view.clip
        # A line is drawn whole or not at all, so half letters never show.
        if size < SMALLEST_TEXT or top < clip[1] or top + line_pitch(size) > clip[3] + 2:
            return
        # Drop letters that stick out on the left, then on the right.
        while text and left < clip[0]:
            left += text_width(text[0], size)
            text = text[1:]
        while text and left + text_width(text, size) > clip[2]:
            text = text[:-1]
        if text.strip():
            self.ops.append(Words(left, top, text, size, color))

    # Add a block of text that wraps and ends inside the given area.
    def block(self, x: float, y: float, w: float, h: float, text: str, color: Color = BRIGHT) -> None:
        if BODY_SIZE * self.view.zoom < SMALLEST_TEXT:
            return
        for line in layout_lines(text, w, h, BODY_SIZE):
            self.words(x, y, line, BODY_SIZE, color)
            y += line_pitch(BODY_SIZE)


# Draw the whole canvas for a screen of the given size.
def draw_canvas(session: CanvasSession, width: float, height: float) -> list:
    ops: list = []
    camera = session.camera
    view = View(camera.pan_x, camera.pan_y, camera.zoom, (0.0, 0.0, float(width), float(height)))
    _draw_scene(ops, session, session.scene, view, (session.folder,))
    return ops


# Draw every visible card of one canvas. The chain names the canvases it is seen through.
def _draw_scene(ops: list, session: CanvasSession, scene: Scene, view: View, chain: tuple[Path, ...]) -> None:
    for placed in scene.layout():
        # Skip what cannot be seen before doing any work for it.
        if overlap(view.rect(placed.x, placed.y, placed.w, placed.h), view.clip) is not None:
            _draw_card(ops, session, placed, view, chain)


# Say what a card is called on its title line.
def _title(card: SceneCard) -> str:
    name = card.label or card.source_path or card.placement_id
    # A link says at once that it comes from elsewhere, and from where.
    if card.proxy is not None:
        return f"↗ {name} ({card.proxy['canvas']})"
    if card.kind == "folder":
        return f"{name}/"
    if card.kind == "portal":
        target = portal_target_path(card) or "no target"
        return f"→ {target}" if name == target else f"{name} → {target}"
    if card.kind == "group":
        return f"{name} ({len(card.members or ())})"
    return name


# Draw one card: frame, title and whatever its representation shows.
def _draw_card(ops: list, session: CanvasSession, placed: Placed, view: View, chain: tuple[Path, ...]) -> None:
    card = placed.card
    open_group = card.members is not None and not card.collapsed
    # Everything on a card is laid out at its normal size and then enlarged, so text grows with the box.
    scale = text_scale(card.kind, placed.w, placed.h, open_group)
    left, top, _right, _bottom = view.rect(placed.x, placed.y, 0, 0)
    pen = _Pen(ops, View(left, top, view.zoom * scale, view.clip))
    x, y, w, h = 0.0, 0.0, placed.w / scale, placed.h / scale
    fill, border = STYLES.get(card.kind, STYLES["file"])
    if card.kind == "group" and card.collapsed:
        fill, border = FOLDED_GROUP
    if card.proxy is not None:
        border = WARN if card.missing else LINKED
    pen.box(x, y, w, h, fill, SELECTED if card.selected else border, 2.0)

    inner_w = w - 2 * PAD
    if card.kind == "note" and card.representation_id == "virtual_note" and card.proxy is None:
        # A note is all words; it needs no title.
        pen.block(x + PAD, y + PAD, inner_w, h - 2 * PAD, card.note_text or "Empty note", BRIGHT if card.note_text else DIM)
    else:
        # In portals and groups something fixed lies below the name, so the name has only that much room.
        fixed = {"portal": TITLE_H, "group": GROUP_TITLE_H + GROUP_PAD if open_group else h}.get(card.kind)
        title_h = _draw_name(pen, _title(card), inner_w, h if fixed is None else fixed)
        if card.kind == "portal":
            _draw_portal_inside(ops, session, placed, view, chain)
        elif card.missing:
            # Show the last known words, so a broken link is still useful.
            lost = f"Source not found: {card.proxy['canvas'] if card.proxy else card.source_path}\n{card.note_text}"
            pen.block(x + PAD, y + title_h, inner_w, h - title_h - PAD, lost, WARN)
        elif card.kind == "note" and card.representation_id == "virtual_note":
            pen.block(x + PAD, y + title_h, inner_w, h - title_h - PAD, card.note_text or "Empty note")
        elif card.kind != "group":
            _draw_body(pen, session, card, chain[-1], (x, y + title_h, w, h - title_h))

    # Show the resize corner on chosen cards that can be resized. It does not grow with the text.
    if card.selected and not open_group:
        _Pen(ops, view).box(placed.x + placed.w - 10, placed.y + placed.h - 10, 8, 8, SELECTED, SELECTED)


# Draw a card's name and give the height it takes. Far away it shrinks less than the card, to stay readable.
def _draw_name(pen: _Pen, name: str, width: float, room: float) -> float:
    zoom = pen.view.zoom
    size = TITLE_SIZE
    if size * zoom < READABLE_NAME:
        # Take the readable size, or the biggest one that fits when there is little room.
        size = max(size, min(READABLE_NAME / zoom, room / line_pitch(1000.0) * 1000.0 - 2 / zoom))
    height = line_pitch(size * zoom) / zoom
    top = min(5.0, max(0.0, (max(TITLE_H, height) - height) / 2))
    pen.words(PAD, top, shorten(name, width, size), size, BRIGHT)
    return max(TITLE_H, top + height)


# Draw what a file or folder card shows below its title.
def _draw_body(pen: _Pen, session: CanvasSession, card: SceneCard, folder: Path, area: Rect) -> None:
    x, y, w, h = area
    look = card.representation_id
    if look == "image":
        _draw_picture(pen, card, folder, area)
        return
    if look == "preview":
        lines = cached_preview_lines_for_card(
            session.preview_cache,
            folder,
            card.source_path,
            card.kind,
            max_bytes=DEFAULT_PREVIEW_MAX_BYTES,
            max_lines=DEFAULT_PREVIEW_MAX_LINES,
        )
        text = "\n".join(lines or [])
    elif look in ("properties", "properties_raw"):
        mode = "raw" if look == "properties_raw" else "friendly"
        text = "\n".join(properties_lines_for_card(folder, card.source_path, card.kind, mode=mode))
    elif look == "path_name":
        text = card.kind
    else:
        text = ""
    pen.block(x + PAD, y, w - 2 * PAD, h - PAD, text, DIM if look == "path_name" else BRIGHT)


# Draw an image file so that it fills the card below the title.
def _draw_picture(pen: _Pen, card: SceneCard, folder: Path, area: Rect) -> None:
    x, y, w, h = area
    path = folder / (card.source_path or "")
    try:
        info = path.stat()
    except OSError:
        pen.block(x + PAD, y, w - 2 * PAD, h - PAD, "\n".join(image_fallback_lines("Cannot read file")), WARN)
        return
    # Changing the file changes the key, so a new version is loaded and an old one is not.
    key = (str(path), info.st_mtime_ns, info.st_size)
    rect = pen.view.rect(x + 2, y, w - 4, h - 2)
    seen = overlap(rect, pen.view.clip)
    if seen is not None:
        pen.ops.append(Picture(key, str(path), *rect, clip=seen if seen != rect else None))


# Draw what is seen through an open portal, or a line that says why there is nothing.
def _draw_portal_inside(ops: list, session: CanvasSession, placed: Placed, view: View, chain: tuple[Path, ...]) -> None:
    projection = get_portal_projection(placed.card)
    x, y, w, h = portal_inner_rect(placed.x, placed.y, placed.w, placed.h)
    if not projection["open"]:
        hint = "Double-click to enter" if portal_target_path(placed.card) else "Right-click to set a target"
        # The hint grows with the portal, like its name.
        scale = text_scale("portal", placed.w, placed.h)
        left, top, _right, _bottom = view.rect(placed.x, placed.y, 0, 0)
        pen = _Pen(ops, View(left, top, view.zoom * scale, view.clip))
        pen.block(PAD, TITLE_H, placed.w / scale - 2 * PAD, placed.h / scale - TITLE_H - PAD, hint, DIM)
        return
    clip = overlap(view.rect(x, y, w, h), view.clip)
    if clip is None:
        return
    pen = _Pen(ops, view)
    pen.box(x, y, w, h, INSIDE, INSIDE)
    look = session.look_inside(placed.card, chain)
    if look.scene is None:
        pen.block(x + PAD, y + PAD, w - 2 * PAD, h - 2 * PAD, look.status, WARN)
        return
    # The inside has its own camera, but it grows and shrinks together with the frame.
    left, top, _right, _bottom = view.rect(x + projection["pan_x"], y + projection["pan_y"], 0, 0)
    inner = View(left, top, view.zoom * projection["zoom"], clip)
    _draw_scene(ops, session, look.scene, inner, look.chain)
