# Says what to draw as plain data: boxes, words and pictures. A painter puts them on the window.

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING, Iterable, Iterator

from hypergraph_library import Kind
from workspace_shell_dpg import desktop
from workspace_shell_dpg.class_cards import CLASS, GONE, class_lines, info_of, line_height
from workspace_shell_dpg.class_cards import ROOM as CLASS_ROOM
from workspace_shell_dpg.class_cards import SIZE as CLASS_TEXT
from workspace_shell_dpg.class_cards import TITLE as CLASS_TITLE
from workspace_shell_dpg.flow import is_pipe
from workspace_shell_dpg.kinds import color_of, is_color
from workspace_shell_dpg.image_preview import image_fallback_lines
from workspace_shell_dpg.hittest import RESIZE_SQUARE_PX, fit_corner
from workspace_shell_dpg.navigation import resolve_portal_target_folder
from workspace_shell_dpg.note_view import Row, lay_out_note
from workspace_shell_dpg.portal_projection import get_portal_projection, portal_inner_rect
from workspace_shell_dpg.file_types import FileType, type_of
from workspace_shell_dpg.page import Grid, Page, Patch, Reel, lay_out, lay_out_whole
from workspace_shell_dpg.scrolling import BAR, Scrolled
from workspace_shell_dpg.properties import properties_lines_for_card
from workspace_shell_dpg.code_colours import coloured_lines
from workspace_shell_dpg.piece_cards import PIECES, places_of, share_lines
from workspace_shell_dpg.relations import WORD_PAD, WORD_SIZE, relation_size, relation_text, seen_box
from workspace_shell_dpg.rows import HEADER_H, Cells, order, row_height, spans
from workspace_shell_dpg.saved_views import kind_of
from workspace_shell_dpg.scene import (
    clip_line,
    GROUP_PAD,
    FILE_LOOKS,
    GROUP_TITLE_H,
    METER_LOOKS,
    gone_in,
    has_arrived,
    part_wanted,
    scrolls,
    Placed,
    Scene,
    SceneCard,
    edge_point,
    portal_target_path,
    has_contents,
    is_canvas_link,
    name_scale,
)
from workspace_shell_dpg.meters import Value, end_of_scale, latest
from workspace_shell_dpg.runner import MOST_PAST, Run
from workspace_shell_dpg.sketches import INK, INNER_SIZE, TEXT_ROOM, TEXT_SIZE, Sketch, by_hand, cut_area, dashes, hatching, outline, sketch_of
from workspace_shell_dpg.playing import CONTROLS, THICK, Player, lay_controls
from workspace_shell_dpg.views import DRAWN, RENDERED, ROWS
from workspace_shell_dpg.databases import PORTION
from workspace_shell_dpg.web_pages import STRIP
from workspace_shell_dpg.session import CanvasSession
from workspace_shell_dpg.values import filled
from workspace_shell_dpg.sending import changes_in
from workspace_shell_dpg.text_layout import layout_lines, line_pitch, shorten, text_width

if TYPE_CHECKING:
    from workspace_shell_dpg.note_editor import NoteEditor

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
    "command": ((38, 50, 42, 255), (118, 170, 122, 255)),
    "pieces": ((40, 44, 54, 255), (122, 142, 196, 255)),
    "class": ((44, 40, 56, 255), (166, 142, 206, 255)),
    "portal": ((36, 68, 72, 255), (88, 188, 178, 255)),
    "link": ((34, 46, 52, 255), (88, 188, 178, 255)),
    "group": ((255, 255, 255, 10), (150, 150, 165, 200)),
}
# The line above each piece of a file.
PIECE_TITLE: Color = (52, 58, 74, 255)
FOLDED_GROUP: tuple[Color, Color] = ((66, 62, 84, 255), (158, 146, 204, 255))
# The arrow, and the box of its word. Relations from folders above are paler.
ARROW: Color = (232, 128, 140, 255)
WORD_BOX: Color = (66, 40, 47, 255)
PALE_ARROW: Color = (232, 128, 140, 120)
PALE_WORD_BOX: Color = (46, 38, 43, 255)
HEAD_LENGTH = 11.0
# How long the marks and the gaps of a broken line are.
DASHES = {"dashed": (9.0, 6.0), "dotted": (2.5, 5.0)}
# The ground of the canvas, inside a hollow arrow head.
GROUND: Color = (37, 37, 38, 255)
UNLOCKED: Color = (255, 128, 48, 255)
LINKED: Color = (186, 146, 230, 255)
# Pipes, here and from a folder above.
PIPE_COLOR: Color = (110, 200, 120, 255)
PALE_PIPE: Color = (110, 200, 120, 120)
# A relation of which its program does not speak any more.
PALE_GONE: Color = (240, 170, 120, 110)
# The filled and the empty part of a meter.
METER: Color = (66, 138, 108, 255)
# Every other row of a long table.
STRIPE: Color = (60, 65, 78, 255)
TRACK: Color = (24, 30, 28, 255)
# How wide the edge is that shows the type of a file, and how big its word is.
EDGE, TYPE_SIZE = 4.0, 11.0
# How big the icon of the system is.
ICON = 18.0
# The handle that shows where one is in a card that scrolls.
BAR_COLOR: Color = (120, 126, 138, 255)
# What stands in a group that waits for lines.
EMPTY_PLUG = "Nothing has arrived yet. Right-click → Run. Each line of the program becomes a card."
# Behind what is told about a pipe, and how wide that may get.
TOLD_BOX: Color = (37, 37, 38, 220)
MOST_TOLD = 220.0
# How wide the role of an end may get, and how small its letters.
MOST_ROLE = 110.0
SMALLEST_ROLE = 6.0
# An arrow that nobody said anything about.
USUAL = Kind("")
SELECTED: Color = (255, 216, 110, 255)
BAND: Color = (255, 216, 110, 28)
BRIGHT: Color = (238, 238, 240, 255)
DIM: Color = (176, 180, 190, 255)
WARN: Color = (240, 170, 120, 255)
INSIDE: Color = (24, 34, 37, 255)
NOTHING: Color = (0, 0, 0, 0)
# Every second row, a chosen row, and the titles above them.
STRIPE: Color = (255, 255, 255, 8)
CHOSEN_ROW: Color = (92, 82, 44, 255)
TITLES: Color = (48, 51, 60, 255)
# How the words and boxes of a page look.
# The ground of selected words, and the cursor.
CHOSEN: Color = (62, 84, 122, 255)
CURSOR: Color = (255, 216, 110, 255)
PAGE_COLORS: dict[str, Color] = {
    "text": BRIGHT,
    "dim": DIM,
    "comment": (140, 150, 140, 255),
    "keyword": (214, 150, 220, 255),
    "string": (160, 204, 130, 255),
    "number": (232, 170, 110, 255),
    "name": (124, 184, 240, 255),
    "code": (232, 196, 140, 255),
    "heading": (250, 250, 255, 255),
    "link": (124, 184, 240, 255),
    "quote": (178, 186, 206, 255),
    "wrong": WARN,
    "rule": (110, 112, 124, 255),
    "shade": (24, 26, 32, 255),
}

# How far the cards of a group are moved in, in the list.
INDENT = 20.0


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
    font: str = "plain"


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
    # Whether all of the image is to be seen, instead of filling the box.
    whole: bool = False


@dataclass(frozen=True)
class Line:
    x1: float
    y1: float
    x2: float
    y2: float
    color: Color
    thickness: float = 1.0


@dataclass(frozen=True)
class Area:
    # A flat shape without dents.
    points: tuple[tuple[float, float], ...]
    color: Color


@dataclass(frozen=True)
class Ball:
    # A thing seen from far: its middle, half its width, and a ring when it is chosen.
    x: float
    y: float
    size: float
    fill: Color
    ring: Color | None = None


@dataclass(frozen=True)
class Head:
    # The point of an arrow: its tip and the two corners behind it.
    x1: float
    y1: float
    x2: float
    y2: float
    x3: float
    y3: float
    color: Color
    # What is inside, when that is not the same colour.
    fill: Color | None = None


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


# Make the box of a picture smaller, so that all of an image of this size fits in its middle. Small ones are not blown up much.
def fit_picture(picture: Picture, width: float, height: float) -> Picture:
    x1, y1, x2, y2 = picture.x1, picture.y1, picture.x2, picture.y2
    scale = min((x2 - x1) / max(width, 1), (y2 - y1) / max(height, 1))
    left, top = (x1 + x2 - width * scale) / 2, (y1 + y2 - height * scale) / 2
    frame = picture.clip or (x1, y1, x2, y2)
    return replace(picture, x1=left, y1=top, x2=left + width * scale, y2=top + height * scale, clip=frame)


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
    def words(self, x: float, y: float, text: str, size: float, color: Color, font: str = "plain") -> None:
        left, top, _right, _bottom = self.view.rect(x, y, 0, 0)
        size *= self.view.zoom
        clip = self.view.clip
        # A line is drawn whole or not at all, so half letters never show.
        if size < SMALLEST_TEXT or top < clip[1] or top + line_pitch(size) > clip[3] + 2:
            return
        # Drop letters that stick out on the left, then on the right.
        while text and left < clip[0]:
            left += text_width(text[0], size, font)
            text = text[1:]
        while text and left + text_width(text, size, font) > clip[2]:
            text = text[:-1]
        if text.strip():
            self.ops.append(Words(left, top, text, size, color, font))

    # Add a line given in canvas units, cut at the edges of the visible part.
    def line(self, x1: float, y1: float, x2: float, y2: float, color: Color, thickness: float = 1.0) -> None:
        left, top, _right, _bottom = self.view.rect(x1, y1, 0, 0)
        right, bottom, _right, _bottom = self.view.rect(x2, y2, 0, 0)
        seen = clip_line((left, top, right, bottom), self.view.clip)
        if seen is not None:
            self.ops.append(Line(*seen, color, thickness))

    # Add a block of text that wraps and ends inside the given area.
    def block(self, x: float, y: float, w: float, h: float, text: str, color: Color = BRIGHT) -> None:
        if BODY_SIZE * self.view.zoom < SMALLEST_TEXT:
            return
        for line in layout_lines(text, w, h, BODY_SIZE):
            self.words(x, y, line, BODY_SIZE, color)
            y += line_pitch(BODY_SIZE)


# Draw the whole canvas for a screen of the given size.
def draw_canvas(session: CanvasSession, width: float, height: float, held: tuple[str, str, float] | None = None) -> list:
    session.held_control = held
    session.shelf.begin()
    if session.in_rows:
        return _draw_rows(session, float(width), float(height))
    ops: list = []
    camera = session.camera
    view = View(camera.pan_x, camera.pan_y, camera.zoom, (0.0, 0.0, float(width), float(height)))
    _draw_scene(ops, session, session.scene, view, (session.folder,))
    if session.writing is not None:
        # Nothing may cover the words that are being written.
        editor = session.writing
        editor.place = editor.frame = None
        placed = next((one for one in session.scene.layout() if one.card.placement_id == editor.card.placement_id), None)
        if placed is not None:
            editor.frame = view.rect(placed.x, placed.y, placed.w, placed.h)
            _draw_card(ops, session, placed, view, (session.folder,), resizable=False, editor=editor, style=own_style(session.scene, placed.card))
    return ops


# Give the ground and the frame of a card in the colour of the card or that the view has for its kind, or None for the usual ones.
def own_style(scene: Scene, card: SceneCard) -> tuple[Color, Color] | None:
    # The colour that somebody gave to this very card goes first.
    code = card.extra.get("color") or (dict(scene.view.colors).get(kind_of(card)) if scene.view is not None else None)
    if not is_color(code):
        return None
    red, green, blue = bytes.fromhex(code[1:])
    if card.members is not None and not card.collapsed:
        # An open group is only a frame.
        return (red, green, blue, 14), (red, green, blue, 200)
    return (*(round(30 + (part - 30) * 0.25) for part in (red, green, blue)), 255), (red, green, blue, 255)


# Draw the list or the table: the rows that can be seen, and the titles above them.
def _draw_rows(session: CanvasSession, width: float, height: float) -> list:
    ops: list = []
    scene, cells, columns = session.scene, Cells(session.scene), spans(session.perspective, width, session.scene.view)
    high, size = row_height(scene), BODY_SIZE * (scene.view.letters if scene.view is not None else 1.0)
    # Rows end below the titles, and both have life size.
    pen = _Pen(ops, View(0.0, session.camera.pan_y, 1.0, (0.0, HEADER_H, width, height)))
    first = max(0, int(-session.camera.pan_y // high))
    last = first + int(height // high) + 2
    for number, (card, depth) in enumerate(order(scene, cells)[first:last], first):
        top = HEADER_H + number * high
        fill = CHOSEN_ROW if card.selected else STRIPE if number % 2 else NOTHING
        pen.box(0.0, top, width, high, fill, fill)
        # A small box in the colour of its kind stands before every name.
        inside, frame = (_word_ground(card), _relation_color(replace(card, selected=False))) if card.ends else own_style(scene, card) or STYLES.get(card.kind, STYLES["file"])
        frame = UNLOCKED if card.placement_id in scene.unlocked else WARN if card.missing else LINKED if card.proxy else frame
        indent = PAD + depth * INDENT
        pen.box(indent, top + (high - 10.0) / 2, 10.0, 10.0, inside, frame)
        for key, _title, left, wide in columns:
            start = left + (indent + 18.0 if key == "name" else PAD)
            color = BRIGHT if key == "name" and not card.missing else DIM
            text = shorten(cells.text(card, key), max(0.0, left + wide - start - PAD), size)
            pen.words(start, top + (high - line_pitch(size)) / 2, text, size, color)
    _draw_titles(_Pen(ops, View(0.0, 0.0, 1.0, (0.0, 0.0, width, height))), scene, columns, width)
    return ops


# Draw the titles of the columns, with an arrow at the one that sorts the table.
def _draw_titles(pen: _Pen, scene: Scene, columns: list, width: float) -> None:
    pen.box(0.0, 0.0, width, HEADER_H, TITLES, TITLES)
    column, turned = scene.sorting
    for key, title, left, wide in columns:
        text = shorten(title, max(0.0, wide - 2 * PAD - 14.0), BODY_SIZE)
        pen.words(left + PAD, (HEADER_H - line_pitch(BODY_SIZE)) / 2, text, BODY_SIZE, DIM)
        if scene.perspective == "table" and key == column:
            x, tip, back = left + PAD + text_width(text, BODY_SIZE) + 9.0, HEADER_H / 2 - 3.0, HEADER_H / 2 + 3.0
            tip, back = (back, tip) if turned else (tip, back)
            pen.ops.append(Head(x, tip, x - 4.0, back, x + 4.0, back, SELECTED))


# Draw the rectangle that chooses cards, as far as it is on the canvas.
def draw_band(band: Rect, width: float, height: float) -> list:
    seen = overlap(band, (0.0, 0.0, float(width), float(height)))
    return [Box(*seen, BAND, SELECTED)] if seen is not None else []


# Draw every visible card of one canvas. The chain names the canvases it is seen through.
def _draw_scene(ops: list, session: CanvasSession, scene: Scene, view: View, chain: tuple[Path, ...]) -> None:
    layout = scene.layout()
    boxes = {placed.card.placement_id: (placed.x, placed.y, placed.w, placed.h) for placed in layout}
    # An arrow to another relation ends at its word as it is seen.
    boxes |= {placed.card.placement_id: seen_box(boxes[placed.card.placement_id], view.zoom) for placed in layout if placed.card.ends}
    # In the graph arrows run behind the cards, or they would cross out their names.
    behind = scene.perspective == "graph"
    around = scene.groups_around()
    for placed in layout if behind else ():
        if placed.card.ends is not None:
            _draw_arrows(ops, placed, boxes, view, _passing(session, placed.card, chain[-1]))
    for placed in layout:
        # An arrow can be on screen while its word is not, so it decides for itself what is seen.
        if placed.card.ends is not None:
            passing = _passing(session, placed.card, chain[-1])
            if not behind:
                _draw_arrows(ops, placed, boxes, view, passing)
            _draw_word(ops, placed, view, _filter_failed(session, placed.card, chain[-1]), passing)
            continue
        # Skip what cannot be seen before doing any work for it.
        if overlap(view.rect(placed.x - 8.0, placed.y - 8.0, placed.w + 16.0, placed.h + 16.0), view.clip) is not None:
            name = placed.card.placement_id
            # The note that is being written is drawn at the end, above everything else.
            if session.writing is not None and scene is session.scene and name == session.writing.card.placement_id:
                continue
            sketch = sketch_of(placed.card) if scene.perspective == "canvas" else None
            if sketch is not None:
                draw_sketch(ops, placed, sketch, view)
                continue
            placed = replace(placed, card=filled(scene, placed.card, around))
            _draw_card(ops, session, placed, view, chain, name in scene.unlocked, scene.perspective == "canvas", style=own_style(scene, placed.card))


# Draw something that was drawn: its inside, its line, its words, and when it is chosen a frame with a corner.
def draw_sketch(ops: list, placed: Placed, sketch: Sketch, view: View) -> None:
    card, zoom = placed.card, view.zoom
    code = card.extra.get("color")
    color = (*bytes.fromhex((code if is_color(code) else INK)[1:]), 255)
    left, top, right, bottom = view.rect(placed.x, placed.y, placed.w, placed.h)
    path = outline(sketch, left, top, right - left, bottom - top)
    thick = max(1.0, sketch.width * zoom)
    if sketch.shape in ("rectangle", "ellipse", "diamond") and sketch.fill in ("light", "full"):
        inside = cut_area(path[:-1], view.clip)
        # The light one is mixed with the ground, so that words on it can be read.
        flat = color if sketch.fill == "full" else (*(round(34 + (part - 34) * 0.28) for part in color[:3]), 255)
        if len(inside) > 2:
            ops.append(Area(tuple(inside), flat))
    if sketch.shape != "text":
        strokes = by_hand(path, card.placement_id, 2.2 * zoom) if sketch.rough else [path]
        if sketch.shape in ("rectangle", "ellipse", "diamond") and sketch.fill == "hatch":
            for one, other in hatching(path, max(4.0, 9.0 * zoom)):
                seen = clip_line((*one, *other), view.clip)
                if seen is not None:
                    ops.append(Line(*seen, color, max(1.0, zoom)))
        for stroke in strokes:
            _draw_stroke(ops, stroke, sketch, color, thick, view)
        if sketch.shape == "arrow":
            # The head points as the last part of the line does.
            (x1, y1), (x2, y2) = path[-2], path[-1]
            if view.clip[0] <= x2 <= view.clip[2] and view.clip[1] <= y2 <= view.clip[3]:
                ops += _head(x1, y1, x2, y2, (10.0 + 2.0 * sketch.width) * zoom, color, "open", thick)
    if card.note_text:
        _draw_sketch_words(ops, card, sketch, (placed.x, placed.y, placed.w, placed.h), color, view)
    if card.selected:
        gap = 5.0
        seen = overlap((left - gap, top - gap, right + gap, bottom + gap), view.clip)
        if seen is not None:
            ops.append(Box(*seen, (0, 0, 0, 0), SELECTED, 1.0))
        side = fit_corner(RESIZE_SQUARE_PX, right - left, bottom - top)
        seen = overlap((right - side, bottom - side, right, bottom), view.clip)
        if seen is not None:
            ops.append(Box(*seen, SELECTED, SELECTED))


# Draw one stroke of a drawing: whole, in dashes or in dots.
def _draw_stroke(ops: list, path: list[tuple[float, float]], sketch: Sketch, color: Color, thick: float, view: View) -> None:
    if sketch.line != "solid":
        mark, gap = (4.0 * thick, 3.0 * thick) if sketch.line == "dashed" else (thick, 2.0 * thick)
        ops += [Line(*one, *other, color, thick) for one, other in dashes(path, max(2.0, mark), max(3.0, gap), view.clip)]
        return
    for number, (one, other) in enumerate(zip(path, path[1:])):
        seen = clip_line((*one, *other), view.clip)
        if seen is None:
            continue
        ops.append(Line(*seen, color, thick))
        # Thick lines show gaps at their corners, so a dot closes them.
        if thick >= 4.0 and number and view.clip[0] <= one[0] <= view.clip[2] and view.clip[1] <= one[1] <= view.clip[3]:
            ops.append(Ball(*one, thick / 2 - 0.7, color))


# Write the words of a drawing: a text begins at its corner, and in a shape they stand in the middle.
def _draw_sketch_words(ops: list, card: SceneCard, sketch: Sketch, box: Rect, color: Color, view: View) -> None:
    x, y, w, h = box
    alone = sketch.shape == "text"
    size, pen = (TEXT_SIZE if alone else INNER_SIZE) * card.letters, _Pen(ops, view)
    if size * view.zoom < SMALLEST_TEXT:
        return
    # In a round shape there is less room for them.
    inner = w - 2 * TEXT_ROOM if sketch.shape in ("text", "rectangle") else w * 0.7
    room = h if sketch.shape in ("text", "rectangle") else max(h, 3 * line_pitch(size))
    lines = layout_lines(card.note_text, max(inner, size), max(room, line_pitch(size) + 2.0), size)
    top = y + TEXT_ROOM if alone else y + (h - len(lines) * line_pitch(size)) / 2
    # Words on a full ground need another colour than the ground.
    if sketch.fill == "full" and not alone and sketch.shape in ("rectangle", "ellipse", "diamond"):
        color = (20, 22, 28, 255) if sum(color[:3]) > 380 else BRIGHT
    elif sketch.fill == "hatch" and not alone:
        # Between strokes of their own colour they could not be read.
        color = BRIGHT
    for line in lines:
        pen.words(x + TEXT_ROOM if alone else x + (w - text_width(line, size)) / 2, top, line, size, color)
        top += line_pitch(size)


# Choose the colour of a relation: chosen, from a folder above, or an ordinary one.
def _relation_color(card: SceneCard) -> Color:
    if card.selected:
        return SELECTED
    if gone_in(card) and not is_pipe(card):
        return PALE_GONE
    # What can be changed from here is as bright as what was written here.
    pale, own = card.written_in is not None and not card.across, color_of(card.arrow)
    if own is not None:
        return (*own[:3], PALE_ARROW[3]) if pale else own
    if is_pipe(card):
        return PALE_PIPE if card.written_in is not None else PIPE_COLOR
    return PALE_ARROW if pale else ARROW


# Choose the ground for the word of a relation: dark, with a little of the colour of its kind.
def _word_ground(card: SceneCard) -> Color:
    above, own = card.written_in is not None and card.across is None, color_of(card.arrow)
    if own is None:
        return PALE_WORD_BOX if above else WORD_BOX
    share = 0.08 if above else 0.2
    return (*(round(30 + (part - 30) * share) for part in own[:3]), 255)


# Cut a line into dashes or dots, but only where it is seen. They keep their place when the canvas moves.
def _strokes(line: Rect, clip: Rect, style: str, scale: float) -> list[Rect]:
    seen = clip_line(line, clip)
    if seen is None or style not in DASHES:
        return [] if seen is None else [seen]
    x1, y1, x2, y2 = line
    length = math.hypot(x2 - x1, y2 - y1)
    if length < 1.0:
        return [seen]
    along_x, along_y = (x2 - x1) / length, (y2 - y1) / length
    mark, gap = (part * scale for part in DASHES[style])
    begin, end = (math.hypot(x - x1, y - y1) for x, y in (seen[:2], seen[2:]))
    # Count from the start of the whole line, so that it does not crawl.
    strokes, at = [], math.floor(begin / (mark + gap)) * (mark + gap)
    while at < end:
        near, far = max(at, begin), min(at + mark, end)
        if near < far:
            strokes.append((x1 + near * along_x, y1 + near * along_y, x1 + far * along_x, y1 + far * along_y))
        at += mark + gap
    return strokes


# Draw the lines from the word of a relation to everything it joins, with an arrow head at all but the first.
def _draw_arrows(ops: list, placed: Placed, boxes: dict[str, Rect], view: View, passing: Run | None = None) -> None:
    card, color = placed.card, _relation_color(placed.card)
    mid_x, mid_y = placed.x + placed.w / 2, placed.y + placed.h / 2
    # While a flow runs its arrows are thicker.
    thickness = max(1.0, min(3.0, 2.0 * view.zoom)) + (2.0 if passing is not None and passing.flowing else 0.0)
    kind, scale = card.arrow or USUAL, max(0.6, min(1.6, view.zoom))
    thickness *= 2.0 if kind.line == "thick" else 1.0
    for place, name in enumerate(card.ends):
        edge = edge_point(boxes[name], mid_x, mid_y)
        # When the word lies on the card itself there is no room for a line.
        if edge is None:
            continue
        x1, y1, _right, _bottom = view.rect(mid_x, mid_y, 0, 0)
        x2, y2, _right, _bottom = view.rect(*edge, 0, 0)
        ops += [Line(*stroke, color, thickness) for stroke in _strokes((x1, y1, x2, y2), view.clip, kind.line, scale)]
        inside = view.clip[0] <= x2 <= view.clip[2] and view.clip[1] <= y2 <= view.clip[3]
        # On a tag the first card here is the subject only when that is not elsewhere.
        if (place > 0 or card.subject_away) and inside:
            ops += _head(x1, y1, x2, y2, HEAD_LENGTH * scale, color, kind.head, thickness)
        role = kind.role(card.places[place] if card.places else place)
        if role and inside:
            _draw_role(ops, role, seen_box((placed.x, placed.y, placed.w, placed.h), view.zoom), edge, view)


# Say whether the filter on a pipe ended badly and said why. Without words it may only have found nothing.
def _filter_failed(session: CanvasSession, card: SceneCard, folder: Path) -> bool:
    run = session.output_at(card, folder) if is_pipe(card) else None
    return run is not None and run.failed and run.complained


# Draw the word of a relation. It covers the place where the lines meet.
def _draw_word(ops: list, placed: Placed, view: View, failed: bool = False, passing: Run | None = None) -> None:
    card, color = placed.card, WARN if failed and not placed.card.selected else _relation_color(placed.card)
    above = card.written_in is not None and card.across is None
    fill = _word_ground(card)
    x, y, w, h = seen_box((placed.x, placed.y, placed.w, placed.h), view.zoom)
    left, top, _right, _bottom = view.rect(x, y, 0, 0)
    text = relation_text(card)
    # Lay the word out at its normal size and enlarge it with its box.
    wide, high = relation_size(text)
    pen = _Pen(ops, View(left, top, view.zoom * h / high, view.clip))
    pen.box(0.0, 0.0, wide, high, fill, color, 1.0)
    pen.words(WORD_PAD, (high - line_pitch(WORD_SIZE)) / 2, text, WORD_SIZE, DIM if above else BRIGHT)
    if passing is not None:
        # Below the word stands how much went through, and what was the last of it.
        told = shorten(_told(passing), MOST_TOLD, WORD_SIZE)
        w = text_width(told, WORD_SIZE) + WORD_PAD
        pen.box((wide - w) / 2, high + 2, w, high - 2, TOLD_BOX, TOLD_BOX, 1.0)
        pen.words((wide - w + WORD_PAD) / 2, high + 1 + (high - line_pitch(WORD_SIZE)) / 2, told, WORD_SIZE, BRIGHT if passing.flowing else DIM)


# Say in one line how much passed through a pipe, and what was the last of it.
def _told(passing: Run) -> str:
    run = passing.shown_passing
    count = run.passed_count
    if not count:
        return "nothing yet" if passing.running else "nothing passed"
    # A thin gap after every three digits makes big numbers easy to read.
    return f"{count:,} line{'s' if count != 1 else ''} · ".replace(",", " ") + run.passed_last


# Give the run that passes through a relation, or None when it is no pipe or did not take part.
def _passing(session: CanvasSession, card: SceneCard, folder: Path) -> Run | None:
    return session.passing(card, folder) if is_pipe(card) else None


# Write the role of an end beside its line, near the end. Without room between the word and the card it is left out.
def _draw_role(ops: list, role: str, word: Rect, end: tuple[float, float], view: View) -> None:
    start = edge_point(word, *end)
    if start is None or WORD_SIZE * view.zoom < SMALLEST_ROLE:
        return
    across, down = end[0] - start[0], end[1] - start[1]
    length = math.hypot(across, down)
    text = shorten(role, MOST_ROLE, WORD_SIZE)
    wide, high = text_width(text, WORD_SIZE), line_pitch(WORD_SIZE)
    along_x, along_y = across / max(length, 1e-6), down / max(length, 1e-6)
    back = HEAD_LENGTH + 4.0 + (abs(along_x) * wide + abs(along_y) * high) / 2
    if back + (abs(along_x) * wide + abs(along_y) * high) / 2 > length:
        return
    # It stands above its line, or to the right of a steep one.
    side_x, side_y = (along_y, -along_x) if along_x > 0 or (along_x == 0 and along_y > 0) else (-along_y, along_x)
    off = (abs(side_x) * wide + abs(side_y) * high) / 2 + 3.0
    x, y = end[0] - along_x * back + side_x * off - wide / 2, end[1] - along_y * back + side_y * off - high / 2
    left, top, _right, _bottom = view.rect(x, y, 0, 0)
    _Pen(ops, View(left, top, view.zoom, view.clip)).words(0.0, 0.0, text, WORD_SIZE, DIM)


# Build the head of an arrow that comes from one point and ends at another.
def _head(from_x: float, from_y: float, x: float, y: float, length: float, color: Color, look: str = "filled", thickness: float = 2.0) -> list:
    if look == "none":
        return []
    far = max(1e-6, ((x - from_x) ** 2 + (y - from_y) ** 2) ** 0.5)
    along_x, along_y = (x - from_x) / far * length, (y - from_y) / far * length
    # The corners lie one length back and half a length to each side.
    back_x, back_y = x - along_x, y - along_y
    one, other = (back_x - along_y / 2, back_y + along_x / 2), (back_x + along_y / 2, back_y - along_x / 2)
    if look == "open":
        return [Line(*one, x, y, color, thickness), Line(*other, x, y, color, thickness)]
    head = Head(x, y, *one, *other, color, GROUND if look == "hollow" else None)
    # A diamond has a second half that points back.
    return [head, Head(back_x - along_x, back_y - along_y, *one, *other, color)] if look == "diamond" else [head]


# Draw a small picture of a kind: two cards and an arrow between them.
def sample_of(kind: Kind, width: float, height: float) -> list:
    view = View(0.0, 0.0, 1.0, (0.0, 0.0, width, height))
    card = SceneCard("sample", 0.0, 0.0, 0.0, 0.0, label=kind.word or "…", kind="relation", ends=("one", "other"), arrow=kind)
    card.w, card.h = relation_size(shorten(relation_text(card), width * 0.4, WORD_SIZE))
    side, high = 44.0, 40.0
    boxes = {"one": (8.0, (height - high) / 2, side, high), "other": (width - side - 8.0, (height - high) / 2, side, high)}
    placed = Placed(card, (width - card.w) / 2, (height - card.h) / 2, card.w, card.h)
    ops: list = []
    pen = _Pen(ops, view)
    for box in boxes.values():
        pen.box(*box, *STYLES["file"])
    _draw_arrows(ops, placed, boxes, view)
    _draw_word(ops, placed, view)
    return ops


# Draw the icon that the system has for a file or folder at the upper right. Give the room that it takes.
def _draw_icon(ops: list, session: CanvasSession, view: View, placed: Placed, folder: Path) -> float:
    card = placed.card
    # Very small icons are only noise, and narrow cards need their room for the name.
    if card.kind not in ("file", "folder") or card.missing or card.proxy is not None or not card.source_path or ICON * view.zoom < 10.0 or placed.w < 5 * ICON:
        return 0.0
    path = desktop.desktop().icon_of(folder / card.source_path)
    if path is None:
        return 0.0
    rect = view.rect(placed.x + placed.w - ICON - 6.0, placed.y + 6.0, ICON, ICON)
    seen = overlap(rect, view.clip)
    if seen is not None:
        ops.append(Picture(("icon", str(path)), str(path), *rect, clip=seen if seen != rect else None, whole=True))
    return ICON + 6.0


# Mark the type of a file: a coloured edge, and its word at the right of the name where there is room. Give the room that the word takes.
def _draw_type(ops: list, view: View, placed: Placed, kind: FileType, with_word: bool, taken: float) -> float:
    pen = _Pen(ops, view)
    pen.box(placed.x + 1.0, placed.y + 1.0, EDGE, placed.h - 2.0, kind.color, kind.color)
    wide = text_width(kind.words, TYPE_SIZE) + PAD
    if not with_word or wide > placed.w * 0.4:
        return taken
    wide += taken
    pen.words(placed.x + placed.w - wide, placed.y + 7.0, kind.words, TYPE_SIZE, kind.color)
    return wide


# Say what a card is called on its title line.
def _title(card: SceneCard) -> str:
    name = card.label or card.source_path or card.placement_id
    # A link says at once that it comes from elsewhere, and from where.
    if card.proxy is not None:
        return f"↗ {name} ({card.proxy['canvas']})"
    if card.kind == "folder":
        return f"{name}/"
    if card.kind == "command":
        return card.label or "$ " + " ".join(card.note_text.split())
    if is_canvas_link(card):
        return name
    if card.kind == "portal":
        target = portal_target_path(card) or "no target"
        return f"→ {target}" if name == target else f"{name} → {target}"
    if card.kind == "group":
        waits = len(changes_in(card))
        waiting = f" · {waits} {'change waits' if waits == 1 else 'changes wait'}" if waits else ""
        return f"{name} ({len(card.members or ())}){waiting}"
    return name


# Draw one card: frame, title and whatever its representation shows.
def _draw_card(
    ops: list, session: CanvasSession, placed: Placed, view: View, chain: tuple[Path, ...], unlocked: bool = False, resizable: bool = True,
    editor: NoteEditor | None = None, style: tuple[Color, Color] | None = None,
) -> None:
    card = placed.card
    open_group = card.members is not None and not card.collapsed
    left, top, _right, _bottom = view.rect(placed.x, placed.y, 0, 0)
    # The name grows with the height of the card. Contents have the letters the user gave them.
    of_name = name_scale(card, placed.w, placed.h)
    of_contents = card.letters if has_contents(card) else 1.0 if card.representation_id == "image" else of_name
    # Both are laid out at their normal size and then enlarged.
    pen = _Pen(ops, View(left, top, view.zoom * of_contents, view.clip))
    x, y, w, h = 0.0, 0.0, placed.w / of_contents, placed.h / of_contents
    link = is_canvas_link(card)
    fill, border = STYLES.get("link" if link else card.kind, STYLES["file"])
    if card.kind == "group" and card.collapsed:
        fill, border = FOLDED_GROUP
    fill, border = style or (fill, border)
    # What comes from elsewhere looks the same, whether a link or a program brought it.
    if card.proxy is not None or has_arrived(card):
        border = LINKED
    if card.missing or gone_in(card):
        border = WARN
    # A card whose real file can be changed must be seen at a glance.
    if unlocked:
        border = UNLOCKED
    pen.box(x, y, w, h, fill, SELECTED if card.selected else border, 2.0)

    inner_w = w - 2 * PAD
    if card.kind == "note" and card.representation_id == "virtual_note" and card.proxy is None:
        # A note is all words; it needs no title.
        _draw_note(pen, session, card, chain[-1], (x + PAD, y + PAD, inner_w, h - 2 * PAD), editor)
    elif card.kind == CLASS and card.representation_id == CLASS and card.proxy is None:
        # UML writes the name of a class in the middle, so it is drawn with the rest.
        _draw_class(pen, session, card, chain[-1], w, h)
    else:
        # In portals and groups something fixed lies below the name, so the name has only that much room.
        whole = placed.h / of_name
        room = {"portal": TITLE_H, "group": GROUP_TITLE_H + GROUP_PAD if open_group else whole}.get("link" if link else card.kind, whole)
        name_pen = _Pen(ops, View(left, top, view.zoom * of_name, view.clip))
        name = f"unlocked · {_title(card)}" if unlocked else _title(card)
        # The margin does not grow, so that the name starts right above the contents.
        margin = PAD / of_name
        kind = type_of(card.source_path or card.label) if card.kind == "file" else None
        icon = _draw_icon(ops, session, view, placed, chain[-1])
        taken = _draw_type(ops, view, placed, kind, card.representation_id != "path_name", icon) if kind is not None else icon
        title_h = _draw_name(name_pen, name, (placed.w - taken) / of_name - 2 * margin, room, margin, underlined=link) * of_name / of_contents
        if link:
            _draw_way(pen, card, chain[-1], (x, y + title_h, w, h - title_h))
        elif card.kind == "portal":
            _draw_portal_inside(ops, session, placed, view, chain)
        elif card.missing:
            # Show the last known words, so a broken link is still useful.
            lost = f"Source not found: {card.proxy['canvas'] if card.proxy else card.source_path}\n{card.note_text}"
            if card.leads_to is not None:
                lost = f"Cannot be reached: {card.leads_to}"
            pen.block(x + PAD, y + title_h, inner_w, h - title_h - PAD, lost, WARN)
        elif card.kind == "note" and card.representation_id == "virtual_note":
            _draw_note(pen, session, card, chain[-1], (x + PAD, y + title_h, inner_w, h - title_h - PAD), editor)
        elif open_group and not card.members:
            pen.block(x + PAD, y + title_h, inner_w, h - title_h - PAD, EMPTY_PLUG, DIM)
        elif card.kind != "group":
            _draw_body(pen, session, card, chain[-1], (x, y + title_h, w, h - title_h))

    # Show the resize corner on chosen cards that can be resized. It is as big on screen at every zoom.
    if card.selected and not open_group and resizable:
        size = fit_corner(RESIZE_SQUARE_PX, placed.w * view.zoom, placed.h * view.zoom) / view.zoom
        gap = 2 / view.zoom
        _Pen(ops, view).box(placed.x + placed.w - gap - size, placed.y + placed.h - gap - size, size, size, SELECTED, SELECTED)


# Give the rows of a note that is only looked at, each with its height on the card.
def _with_places(text: str, width: float) -> Iterator[tuple[Row, float]]:
    return ((row, row.y) for row in lay_out_note(text, width, BODY_SIZE))


# Draw rows of a note below each other, as far as there is room, and give the height they take.
def _draw_rich(pen: _Pen, x: float, y: float, w: float, h: float, rows: Iterable[tuple[Row, float]], faded: bool = False) -> float:
    used = 0.0
    for row, top in rows:
        # The first row is tried in any case; the pen leaves out what does not fit.
        if used and top + row.h > h + 2.0:
            break
        if row.styled.shaded:
            pen.box(x - 3.0, y + top, w + 6.0, row.h, PAGE_COLORS["shade"], PAGE_COLORS["shade"])
        if row.styled.rule:
            pen.line(x, y + top + row.h / 2, x + w, y + top + row.h / 2, PAGE_COLORS["rule"])
        for run in row.runs:
            pen.words(x + run.x, y + top, run.text, row.size, DIM if faded else PAGE_COLORS[run.style], run.font)
        used = top + row.h
    return used


# Draw a note while it is written: what is selected, the words, the cursor, and which part of a long note is seen.
def _draw_writing(pen: _Pen, editor: NoteEditor, area: Rect) -> None:
    x, y, w, h = area
    left, top, _right, _bottom = pen.view.rect(x, y, 0, 0)
    editor.place = (left, top, pen.view.zoom)
    editor.view.settle(w, h)
    rows, chosen = editor.view.visible(), editor.buffer.selection()
    lines = editor.buffer.lines
    for row, row_y in rows if chosen is not None else ():
        first, last = (row.line, row.start), (row.line, row.end)
        ends = row.end == len(lines[row.line])
        if chosen[0] > last or chosen[1] < first or (chosen[1] == first and chosen[0] != first):
            continue
        start = row.edges[max(chosen[0], first)[1] - row.start]
        # A selected line break is a little space behind the last word.
        end = row.edges[min(chosen[1], last)[1] - row.start] + (5.0 if ends and chosen[1] > last else 0.0)
        pen.box(x + start, y + row_y, end - start, row.h, CHOSEN, CHOSEN)
    _draw_rich(pen, x, y, w, h, rows)
    cursor = editor.view.place_of(editor.buffer.cursor)
    if cursor is not None:
        high = next(row.h for row, row_y in rows if row_y == cursor[1])
        pen.box(x + cursor[0] - 0.5, y + cursor[1] + 1.0, 1.5, high - 2.0, CURSOR, CURSOR)
    part = editor.view.part_seen()
    if part is not None:
        pen.box(x + w + 1.0, y + part[0] * h, 3.0, (part[1] - part[0]) * h, DIM, DIM)


# Draw the words of a note, and below them what arrives when it is the screen of a pipe.
def _draw_note(pen: _Pen, session: CanvasSession, card: SceneCard, folder: Path, area: Rect, editor: NoteEditor | None = None) -> None:
    if editor is not None:
        _draw_writing(pen, editor, area)
        return
    x, y, w, h = area
    # Far away the words are too small to be drawn.
    readable = BODY_SIZE * pen.view.zoom >= SMALLEST_TEXT
    run, pitch = session.screen_of(card, folder), line_pitch(BODY_SIZE)
    if gone_in(card):
        # Say it in words too, not only with a colour.
        pen.words(x, y, "gone", BODY_SIZE, WARN)
        y, h = y + pitch, h - pitch
    if run is None:
        if not card.note_text:
            pen.block(x, y, w, h, "Empty note", DIM)
        elif readable and h > 0 and scrolls(card) and folder == session.folder and w > BAR / pen.view.zoom:
            rows = list(_with_places(card.note_text, w - BAR / pen.view.zoom))
            place, inner = _scroll_window(pen, session, card, area, (0.0, max((top + row.h for row, top in rows), default=0.0)))
            seen = [(row, top - place.y) for row, top in rows if top + row.h > place.y and top < place.y + h]
            _draw_rich(inner, x, y, w - BAR / pen.view.zoom, h, seen)
            _draw_scroll_bars(pen, place)
        elif readable and h > 0:
            _draw_rich(pen, x, y, w, h, _with_places(card.note_text, w), faded=gone_in(card))
        return
    # Its own words get at most half of the room.
    if card.note_text:
        used = _draw_rich(pen, x, y, w, h / 2, _with_places(card.note_text, w)) if readable else 0.0
        y, h = y + used, h - used
    repeats = f" · every {card.every:g} s" if card.every else ""
    pen.words(x, y, shorten(f"→ {run.status}{repeats}", w, BODY_SIZE), BODY_SIZE, DIM)
    room = max(1, int((h - pitch) // pitch))
    # Like a terminal it shows the end. Lines without end are cut before they are wrapped.
    text = "\n".join(line[:2000] for line in run.shown.lines[-room:])
    for line in layout_lines(text, w, 1e9, BODY_SIZE)[-room:] if text else ():
        y += pitch
        pen.words(x, y, line, BODY_SIZE, BRIGHT)


# Draw a card's name and give the height it takes. Far away it shrinks less than the card, to stay readable.
def _draw_name(pen: _Pen, name: str, width: float, room: float, margin: float, underlined: bool = False) -> float:
    zoom = pen.view.zoom
    size = TITLE_SIZE
    if size * zoom < READABLE_NAME:
        # Take the readable size, or the biggest one that fits when there is little room.
        size = max(size, min(READABLE_NAME / zoom, room / line_pitch(1000.0) * 1000.0 - 2 / zoom))
    height = line_pitch(size * zoom) / zoom
    top = min(5.0, max(0.0, (max(TITLE_H, height) - height) / 2))
    shown = shorten(name, width, size)
    pen.words(margin, top, shown, size, BRIGHT)
    if underlined and shown and size * zoom >= SMALLEST_TEXT:
        pen.line(margin, top + size * 1.2, margin + text_width(shown, size), top + size * 1.2, BRIGHT)
    return max(TITLE_H, top + height)


# Say below the name of a link where it leads, or that nothing is there.
def _draw_way(pen: _Pen, card: SceneCard, folder: Path, area: Rect) -> None:
    x, y, w, h = area
    path = portal_target_path(card)
    there = bool(path) and resolve_portal_target_folder(folder, path).is_dir()
    words = path if there else f"Folder not found: {path}" if path else "No target yet"
    # The name says it already when the folder lies right here.
    if words != card.label:
        pen.block(x + PAD, y, w - 2 * PAD, h - PAD, words, DIM if there else WARN)


# Draw what a file or folder card shows below its title.
def _draw_body(pen: _Pen, session: CanvasSession, card: SceneCard, folder: Path, area: Rect) -> None:
    x, y, w, h = area
    look = card.representation_id
    # A Unix link says where it leads before it shows what is there.
    if card.leads_to is not None and look != "path_name":
        pen.words(x + PAD, y, shorten(f"→ {card.leads_to}", w - 2 * PAD, BODY_SIZE), BODY_SIZE, DIM)
        y, h = y + line_pitch(BODY_SIZE), h - line_pitch(BODY_SIZE)
        area = (x, y, w, h)
    if look == "image":
        _draw_picture(pen, folder / (card.source_path or ""), area)
        return
    if look in FILE_LOOKS:
        _draw_file(pen, session, card, folder, area)
        return
    if look in ("properties", "properties_raw"):
        mode = "raw" if look == "properties_raw" else "friendly"
        text = "\n".join(properties_lines_for_card(folder, card.source_path, card.kind, mode=mode))
    elif look == "path_name":
        if card.kind == "file" and card.leads_to is None:
            kind = type_of(card.source_path or card.label)
            pen.block(x + PAD, y, w - 2 * PAD, h - PAD, kind.words, kind.color)
            return
        text = card.kind if card.leads_to is None else f"→ {card.leads_to}"
    elif look == "output":
        _draw_output(pen, session, card, folder, area)
        return
    elif look in METER_LOOKS:
        _draw_meter(pen, session, card, folder, area)
        return
    elif look == PIECES:
        _draw_pieces(pen, session, card, folder, area)
        return
    else:
        text = ""
    pen.block(x + PAD, y, w - 2 * PAD, h - PAD, text, DIM if look == "path_name" else BRIGHT)


# Draw a class as UML does: its name in the middle, then its attributes and its methods, with strokes between them.
def _draw_class(pen: _Pen, session: CanvasSession, card: SceneCard, folder: Path, w: float, h: float) -> None:
    info = info_of(card, session.classes_in(folder))
    lines = class_lines(info) if info is not None else [(card.label, "title"), ("", "line"), (GONE, "gone")]
    y, bottom = CLASS_ROOM, h - 2.0
    if CLASS_TITLE * pen.view.zoom < READABLE_NAME:
        # From far away only the name can be read, so it gets the room of all the rest.
        name = info.name if info is not None else card.label
        size = max(CLASS_TITLE, min(READABLE_NAME / pen.view.zoom, h / line_pitch(1000.0) * 1000.0))
        shown = shorten(name, w - 2 * CLASS_ROOM, size)
        pen.words((w - text_width(shown, size)) / 2, max(0.0, (h - line_pitch(size)) / 2), shown, size, BRIGHT if info is not None else WARN)
        return
    for number, (words, style) in enumerate(lines):
        high = line_height(style)
        if y + high > bottom or (number + 1 < len(lines) and y + 2 * high > bottom and style == "member"):
            # There is more than fits.
            pen.words(w / 2 - 4.0, min(y, bottom - high), "…", CLASS_TEXT, DIM)
            return
        if style == "line":
            pen.box(0.0, y + high / 2, w, 1.0, STYLES[CLASS][1], STYLES[CLASS][1])
        elif style == "member":
            pen.words(CLASS_ROOM, y, words[: max(0, int((w - 2 * CLASS_ROOM) / text_width("n", CLASS_TEXT, "mono")))], CLASS_TEXT, BRIGHT, "mono")
        else:
            size = CLASS_TITLE if style == "title" else CLASS_TEXT
            words = shorten(words, w - 2 * CLASS_ROOM, size)
            pen.words((w - text_width(words, size)) / 2, y, words, size, {"title": BRIGHT, "gone": WARN}.get(style, DIM))
        y += high


# Draw the pieces of files on a card, each below a line that says where it is. Remember where they stand, for the mouse.
def _draw_pieces(pen: _Pen, session: CanvasSession, card: SceneCard, folder: Path, area: Rect) -> None:
    x, y, w, h = area
    places, pitch = places_of(card), line_pitch(BODY_SIZE)
    if folder == session.folder:
        session.piece_areas[card.placement_id] = []
    # Letters that are too small to be read need no reading.
    if BODY_SIZE * pen.view.zoom < SMALLEST_TEXT:
        return
    seen = [session.gathered.look(folder, place) for place in places]
    lines = [coloured_lines(one.words, Path(one.place.file).name) if not one.problem else ((((one.problem), "bad"),),) for one in seen]
    room = int((h - PAD) // pitch) - len(seen)
    for one, words, count in zip(seen, lines, share_lines([len(one) for one in lines], room)):
        if y + pitch > area[1] + h - PAD / 2:
            break
        top = y
        where = f"{one.place.file} · line {one.line}" if one.line else one.place.file
        pen.box(x + PAD / 2, y, w - PAD, pitch, PIECE_TITLE, PIECE_TITLE)
        pen.words(x + PAD, y, shorten(where, w - 2 * PAD, BODY_SIZE), BODY_SIZE, DIM)
        y += pitch
        for number, line in enumerate(words[:count]):
            left, end = x + PAD, x + w - PAD
            # The last line says that there is more.
            parts = line if number + 1 < count or count == len(words) else (("…", "shade"),)
            for part, style in parts:
                part = part[: max(0, int((end - left) / text_width("n", BODY_SIZE, "mono")))]
                pen.words(left, y, part, BODY_SIZE, WARN if style == "bad" else PAGE_COLORS[style], "mono")
                left += text_width(part, BODY_SIZE, "mono")
            y += pitch
        if folder == session.folder:
            session.piece_areas[card.placement_id].append((top * card.letters, y * card.letters))
        y += 3.0


# Draw what a script said last, below a line that says when that was and how it ended.
def _draw_output(pen: _Pen, session: CanvasSession, card: SceneCard, folder: Path, area: Rect) -> None:
    x, y, w, h = area
    run = session.output_at(card, folder)
    if run is None:
        hint = "Not run yet. Right-click → Run" if card.proxy is None else "Go to the source to run it"
        # Before it runs, a command can be read completely, also when it is too long for one line.
        if card.kind == "command":
            hint = f"{hint}\n{card.note_text}"
        pen.block(x + PAD, y, w - 2 * PAD, h - PAD, hint, DIM)
        return
    failed = run.failed
    repeats = f" · every {card.every:g} s" if card.every else ""
    pen.words(x + PAD, y, shorten(run.status + repeats, w - 2 * PAD, BODY_SIZE), BODY_SIZE, WARN if failed else DIM)
    pitch = line_pitch(BODY_SIZE)
    room = max(1, int((h - PAD - pitch) // pitch))
    # News and the reason of an error stand at the end; the result of a normal run is read from the start.
    lines = run.shown.lines
    lines = lines[-room:] if run.shown.reads_from_the_end else lines[:room]
    # A line without end would take long to wrap, and nobody could see it anyway.
    text = "\n".join(line[:2000] for line in lines)
    pen.block(x + PAD, y + pitch, w - 2 * PAD, h - PAD - pitch, text)


# Draw the numbers in what a script said, or that arrived at a note. Without any, and after an error, show its words.
def _draw_meter(pen: _Pen, session: CanvasSession, card: SceneCard, folder: Path, area: Rect) -> None:
    x, y, w, h = area
    run = session.output_at(card, folder) if card.kind != "note" else session.screen_of(card, folder)
    if run is None and card.kind == "note":
        pen.block(x + PAD, y, w - 2 * PAD, h - PAD, "Nothing has arrived yet", DIM)
        return
    seen = session.numbers_of(run) if run is not None else []
    if run is None or run.shown.failed or not seen:
        _draw_output(pen, session, card, folder, area)
        return
    # The line that says when it ran and whether it still does stays, so that an old number is not taken for a new one.
    pitch = line_pitch(BODY_SIZE)
    repeats = f" · every {card.every:g} s" if card.every else ""
    pen.words(x + PAD, y, shorten(run.status + repeats, w - 2 * PAD, BODY_SIZE), BODY_SIZE, WARN if run.failed else DIM)
    inside = (x + PAD, y + pitch + 2, w - 2 * PAD, h - pitch - 2 - PAD)
    if inside[2] <= 0 or inside[3] <= 0:
        return
    if card.representation_id == "bars":
        _draw_bars(pen, latest(run.shown.lines[-MOST_PAST:]), inside)
    elif card.representation_id == "number":
        _draw_number(pen, seen[-1], inside)
    else:
        # Other names have other numbers, and one line cannot tell them apart.
        _draw_curve(pen, [value for value in seen if value.label == seen[-1].label], inside)


# Draw one number as big as it fits, and its name below.
def _draw_number(pen: _Pen, value: Value, area: Rect) -> None:
    x, y, w, h = area
    pitch = line_pitch(BODY_SIZE)
    # The name needs its line only when there is one, and room for it.
    named = bool(value.label) and h > 3 * pitch
    room = h - pitch if named else h
    size = min(room / line_pitch(1000.0) * 1000.0, w / max(text_width(value.shown, 1000.0), 1.0) * 1000.0) * 0.95
    wide, high = text_width(value.shown, size), line_pitch(size)
    pen.words(x + (w - wide) / 2, y + (room - high) / 2, value.shown, size, BRIGHT)
    if named:
        label = shorten(value.label, w, BODY_SIZE)
        pen.words(x + (w - text_width(label, BODY_SIZE)) / 2, y + room, label, BODY_SIZE, DIM)


# Draw a bar for every number, with its name on the left and itself on the right.
def _draw_bars(pen: _Pen, values: list[Value], area: Rect) -> None:
    x, y, w, h = area
    least, pitch = line_pitch(BODY_SIZE) + 4, line_pitch(BODY_SIZE)
    fitting = max(1, int(h // least))
    # When not all fit, the last place says how many are missing.
    shown = values if len(values) <= fitting else values[: max(1, fitting - 1)]
    row = min(40.0, h / (len(shown) + (len(shown) < len(values))))
    for value in shown:
        share = max(0.0, min(1.0, value.number / end_of_scale(value, [one for one in values if one.most is None])))
        pen.box(x, y, w, row - 3, TRACK, TRACK)
        if share:
            pen.box(x, y, w * share, row - 3, METER, METER)
        middle = y + (row - 3 - pitch) / 2
        number = shorten(value.shown, w - 8, BODY_SIZE)
        wide = text_width(number, BODY_SIZE)
        pen.words(x + w - 4 - wide, middle, number, BODY_SIZE, BRIGHT)
        pen.words(x + 4, middle, shorten(value.label, w - wide - 16, BODY_SIZE), BODY_SIZE, BRIGHT)
        y += row
    if len(shown) < len(values):
        pen.words(x + 4, y, f"and {len(values) - len(shown)} more", BODY_SIZE, DIM)


# Draw numbers as a line from old to new. The latest is written above it.
def _draw_curve(pen: _Pen, values: list[Value], area: Rect) -> None:
    x, y, w, h = area
    pitch, last = line_pitch(BODY_SIZE), values[-1]
    pen.words(x, y, shorten(f"{last.label} {last.shown}".strip(), w, BODY_SIZE), BODY_SIZE, BRIGHT)
    top, high = y + pitch + 2, h - pitch - 2
    if high <= 4:
        return
    numbers = [value.number for value in values]
    # With a known end the scale begins at nought, otherwise the line fills the height.
    known = last.most is not None
    low, up = (min(0.0, *numbers, 0.0), max(last.most, *numbers, 0.0)) if known else (min(numbers), max(numbers))
    span = up - low
    pen.box(x, top, w, high, TRACK, TRACK)
    # Something that never changes runs through the middle.
    heights = [top + high * (1 - ((number - low) / span if span else 0.5)) for number in numbers]
    step = w / max(1, len(heights) - 1)
    if len(heights) == 1:
        heights *= 2
    for place, (one, other) in enumerate(zip(heights, heights[1:])):
        pen.line(x + place * step, one, x + (place + 1) * step, other, METER, 2.0)
    # Between which numbers it moves is said where there is room.
    if not known and span and high > 3 * pitch:
        pen.words(x + 3, top, f"{up:g}", BODY_SIZE, DIM)
        pen.words(x + 3, top + high - pitch, f"{low:g}", BODY_SIZE, DIM)


# Draw what is in a file, or a sign that it comes soon.
def _draw_file(pen: _Pen, session: CanvasSession, card: SceneCard, folder: Path, area: Rect) -> None:
    x, y, w, h = area
    path, look, instead = session.file_shown(card, folder)
    if path is None:
        pen.block(x + PAD, y, w - 2 * PAD, h - PAD, instead, DIM)
        return
    # Letters that are too small to be read need no reading.
    if BODY_SIZE * pen.view.zoom < SMALLEST_TEXT and look != RENDERED and not path.name.lower().endswith(DRAWN):
        return
    page = session.shelf.page(path, look, part_wanted(card), scrolls(card))
    if page is None:
        pen.words(x + PAD, y, "…", BODY_SIZE, DIM)
    elif page.picture:
        _draw_picture(pen, path, area, whole=True)
    elif page.strips:
        _draw_strips(pen, session, card, page, area, scrolls(card) and folder == session.folder)
    elif page.image is not None:
        # The facts get as much room as they need, but at most a third.
        used = _draw_page(pen, page, (x + PAD, y, w - 2 * PAD, h / 3)) + 4.0
        # Only here can it be played, not where one looks through a portal.
        controls = lay_controls(0.0, 0.0, w, y + h) if page.reel is not None and folder == session.folder and session.reel_of(card) is not None else {}
        room = (x, y + used, w, h - used - (CONTROLS if controls else 0.0))
        player = session.player_of(card) if controls else None
        if player is not None and player.picture is not None:
            _draw_film(pen, player, room)
        else:
            _draw_picture(pen, page.image, room, whole=True)
        if controls:
            _draw_controls(pen, session, card, page.reel, player, controls)
    elif page.table is not None and scrolls(card) and folder == session.folder:
        # What the table is called stands above it.
        used = _draw_page(pen, page, (x + PAD, y, w - 2 * PAD, h / 3)) + 4.0
        _draw_table(pen, session, card, page, path, (x + PAD, y + used, w - 2 * PAD, h - used - PAD))
    elif scrolls(card) and folder == session.folder:
        _draw_scrolled(pen, session, card, page, (x + PAD, y, w - 2 * PAD, h - PAD))
    else:
        _draw_page(pen, page, (x + PAD, y, w - 2 * PAD, h - PAD))


# Draw the rows of a long table that are in sight. The names of its columns and the numbers of its rows stay where they are.
def _draw_table(pen: _Pen, session: CanvasSession, card: SceneCard, page: Page, path: Path, area: Rect) -> None:
    x, y, w, h = area
    table, pitch = page.table, line_pitch(BODY_SIZE) + 4.0
    side = text_width("0", BODY_SIZE) * len(str(table.count)) + 14.0
    if w <= side + 30.0 or h <= 3 * pitch:
        return
    place, inner = _scroll_window(pen, session, card, (x + side, y + pitch, w - side, h - pitch), (sum(table.widths), table.count * pitch))
    first, last = int(place.y // pitch), min(table.count, int((place.y + place.seen[1]) // pitch) + 1)
    # Which columns are seen, and where they begin.
    columns, left = [], 0.0
    for number, wide in enumerate(table.widths):
        if left + wide > place.x and left < place.x + place.seen[0]:
            columns.append((number, left - place.x, wide))
        left += wide
    pen.box(x, y, w, pitch, TRACK, TRACK)
    heads = _Pen(pen.ops, replace(pen.view, clip=overlap(pen.view.rect(x + side, y, place.seen[0], pitch), pen.view.clip) or (0.0, 0.0, 0.0, 0.0)))
    for number, at, wide in columns:
        heads.words(x + side + at + 4.0, y + 2.0, shorten(table.columns[number], wide - 8.0, BODY_SIZE), BODY_SIZE, BRIGHT)
    numbers = _Pen(pen.ops, replace(pen.view, clip=overlap(pen.view.rect(x, y + pitch, side, place.seen[1]), pen.view.clip) or (0.0, 0.0, 0.0, 0.0)))
    # Each portion is asked for once, and what is not there yet is a sign.
    portions = {}
    for number in range(first // PORTION, (last - 1) // PORTION + 1):
        found = session.shelf.page(path, f"{ROWS}{page.part} {number}", page.part)
        portions[number] = found.blocks[0].rows if found is not None and found.blocks and isinstance(found.blocks[0], Grid) else ()
    for row in range(first, last):
        top = y + pitch + row * pitch - place.y + 2.0
        if row % 2:
            inner.box(x + side, top - 2.0, place.seen[0], pitch, STRIPE, STRIPE)
        numbers.words(x + 2.0, top, str(row + 1), BODY_SIZE, DIM)
        cells = portions[row // PORTION]
        if row % PORTION >= len(cells):
            inner.words(x + side + 4.0, top, "…", BODY_SIZE, DIM)
            continue
        for number, at, wide in columns:
            inner.words(x + side + at + 4.0, top, shorten(cells[row % PORTION][number], wide - 8.0, BODY_SIZE), BODY_SIZE, BRIGHT)
    _draw_scroll_bars(pen, place)


# Leave a place for the picture of the film that plays. The window fills it, many times a second.
def _draw_film(pen: _Pen, player: Player, area: Rect) -> None:
    x, y, w, h = area
    if w <= 4 or h <= 4:
        return
    rect = pen.view.rect(x + 2, y, w - 4, h - 2)
    seen = overlap(rect, pen.view.clip)
    if seen is not None:
        pen.ops.append(Picture(("film", *player.size), "", *rect, clip=seen if seen != rect else None, whole=True))


# Write how long something is, or where one is in it.
def _moment(seconds: float) -> str:
    whole = int(seconds + 1e-6)
    hours, minutes = whole // 3600, whole // 60 % 60
    return f"{hours}:{minutes:02d}:{whole % 60:02d}" if hours else f"{minutes}:{whole % 60:02d}"


# Draw the button, the time and the bars of a film or a sound.
def _draw_controls(pen: _Pen, session: CanvasSession, card: SceneCard, reel: Reel, player: Player | None, controls: dict[str, Rect]) -> None:
    held = session.held_control[1:] if session.held_control is not None and session.held_control[0] == card.placement_id else None
    at = player.at if player is not None else 0.0
    # While the bar is held it says where one would go.
    if held is not None and held[0] == "place":
        at = held[1] * reel.length
    x, y, w, h = controls["play"]
    middle = y + h / 2
    if player is not None and player.playing:
        for left in (x + 9.0, x + 17.0):
            pen.box(left, middle - 7.0, 5.0, 14.0, BRIGHT, BRIGHT)
    else:
        tip = pen.view.rect(x + 24.0, middle, 0, 0)[:2]
        back = pen.view.rect(x + 9.0, middle - 8.0, 0, 16.0)
        # An arrow head cannot be cut, so it is drawn only when all of it is seen.
        if overlap((back[0], back[1], tip[0], back[3]), pen.view.clip) == (back[0], back[1], tip[0], back[3]):
            pen.ops.append(Head(*tip, back[0], back[1], back[0], back[3], BRIGHT))
    if "time" in controls:
        x, y, w, h = controls["time"]
        # A round number of seconds, so that the end is really reached.
        words = f"{_moment(at)} / {_moment(round(reel.length))}" if reel.length else _moment(at)
        pen.words(x, middle - line_pitch(BODY_SIZE) / 2, shorten(words, w, BODY_SIZE), BODY_SIZE, DIM)
    loud = held[1] if held is not None and held[0] == "volume" else session.volume / 100
    for name, share in (("place", at / reel.length if reel.length else 0.0), ("volume", loud)):
        if name in controls:
            x, y, w, h = controls[name]
            pen.box(x, middle - THICK / 2, w, THICK, TRACK, TRACK)
            if share > 0:
                pen.box(x, middle - THICK / 2, w * min(1.0, share), THICK, METER if name == "place" else BAR_COLOR, METER if name == "place" else BAR_COLOR)


# Draw a long picture as wide as the card, but only those strips of it that are in sight.
def _draw_strips(pen: _Pen, session: CanvasSession, card: SceneCard, page: Page, area: Rect, moving: bool) -> None:
    x, y, w, h = area[0] + 2, area[1], area[2] - 4, area[3] - 2
    bar = BAR / pen.view.zoom if moving else 0.0
    if w <= bar + 4 or h <= bar + 4:
        return
    scale = (w - bar) / page.size[0]
    long, note = page.size[1] * scale, line_pitch(BODY_SIZE) * len(page.blocks)
    if moving:
        place, inner = _scroll_window(pen, session, card, (x, y, w, h), (w - bar, long + note))
        top = y - place.y
    else:
        clip = overlap(pen.view.rect(x, y, w, h), pen.view.clip)
        if clip is None:
            return
        place, inner, top = None, _Pen(pen.ops, replace(pen.view, clip=clip)), y
    # All strips are equally high, but the last one ends with the picture.
    for number, strip in enumerate(page.strips):
        start = number * STRIP * scale
        rect = inner.view.rect(x, top + start, w - bar, min(STRIP * scale, long - start))
        seen = overlap(rect, inner.view.clip)
        if seen is not None:
            inner.ops.append(Picture((str(strip),), str(strip), *rect, clip=seen if seen != rect else None))
    if page.blocks:
        _draw_page(inner, page, (x + PAD, top + long, w - bar - PAD, note))
    if place is not None:
        _draw_scroll_bars(pen, place)


# Draw the part of a long page at which one is, with a bar at each side that goes on.
def _draw_scrolled(pen: _Pen, session: CanvasSession, card: SceneCard, page: Page, area: Rect) -> None:
    x, y, w, h = area
    bar = BAR / pen.view.zoom
    if w <= bar or h <= bar:
        return
    laid = lay_out_whole(page, w - bar, BODY_SIZE)
    place, inner = _scroll_window(pen, session, card, area, (laid.wide, laid.high))
    for shape in laid.between(place.y, place.y + h):
        left, top, color = x + shape.x - place.x, y + shape.y - place.y, PAGE_COLORS[shape.style]
        if isinstance(shape, Patch):
            inner.box(left, top, shape.w, shape.h, color, color)
        else:
            inner.words(left, top, shape.text, shape.size, color, shape.font)
    _draw_scroll_bars(pen, place)


# Prepare the window through which a part of something big is seen. Gives the place in it, and a pen that stays inside.
def _scroll_window(pen: _Pen, session: CanvasSession, card: SceneCard, area: Rect, full: tuple[float, float]) -> tuple[Scrolled, _Pen]:
    x, y, w, h = area
    bar = BAR / pen.view.zoom
    place = session.scrolled.setdefault(card.placement_id, Scrolled())
    # A bar takes room, and so may make the other one needed.
    down = full[1] > h
    across = full[0] > w - bar * down
    down = down or full[1] > h - bar * across
    seen = (w - bar * down, h - bar * across)
    place.settle(full, seen)
    left, top, right, bottom = pen.view.rect(x, y, w, h)
    place.tracks = ((left, bottom - BAR, right - BAR * down, bottom) if across else None, (right - BAR, top, right, bottom - BAR * across) if down else None)
    clip = overlap(pen.view.rect(x, y, *seen), pen.view.clip) or (0.0, 0.0, 0.0, 0.0)
    return place, _Pen(pen.ops, replace(pen.view, clip=clip))


# Draw the bars that say where one is.
def _draw_scroll_bars(pen: _Pen, place: Scrolled) -> None:
    for track, bar in zip(place.tracks, place.bars):
        for rect, color in ((track, TRACK), (bar, BAR_COLOR)):
            seen = overlap(rect, pen.view.clip) if rect is not None else None
            if seen is not None:
                pen.ops.append(Box(*seen, color, color, 1.0))


# Draw a page inside an area. Give the height that its words take.
def _draw_page(pen: _Pen, page: Page, area: Rect) -> float:
    x, y, w, h = area
    used = 0.0
    if w <= 0 or h <= 0:
        return used
    for shape in lay_out(page, w, h, BODY_SIZE):
        color = PAGE_COLORS[shape.style]
        if isinstance(shape, Patch):
            pen.box(x + shape.x, y + shape.y, shape.w, shape.h, color, color)
        else:
            pen.words(x + shape.x, y + shape.y, shape.text, shape.size, color, shape.font)
            used = max(used, shape.y + line_pitch(shape.size))
    return used


# Draw an image file so that it fills the card below the title.
def _draw_picture(pen: _Pen, path: Path, area: Rect, whole: bool = False) -> None:
    x, y, w, h = area
    if w <= 4 or h <= 4:
        return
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
        pen.ops.append(Picture(key, str(path), *rect, clip=seen if seen != rect else None, whole=whole))


# Draw what is seen through an open portal, or a line that says why there is nothing.
def _draw_portal_inside(ops: list, session: CanvasSession, placed: Placed, view: View, chain: tuple[Path, ...]) -> None:
    projection = get_portal_projection(placed.card)
    x, y, w, h = portal_inner_rect(placed.x, placed.y, placed.w, placed.h)
    if not projection["open"]:
        hint = "Double-click to enter" if portal_target_path(placed.card) else "Right-click to set a target"
        # The hint grows with the portal, like its name.
        scale = name_scale(placed.card, placed.w, placed.h)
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
