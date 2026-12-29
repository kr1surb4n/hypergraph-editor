# Puts the display list on a DearPyGUI drawlist and looks after fonts and picture textures.

from __future__ import annotations

from array import array
from dataclasses import replace
from pathlib import Path

import dearpygui.dearpygui as dpg

from workspace_shell_dpg.drawing import Area, Ball, Box, Head, Line, Picture, Words, cut_picture, fit_picture
from workspace_shell_dpg.image_preview import cover_uv, decode_image_for_card, image_fallback_lines
from workspace_shell_dpg.text_layout import FONTS, font_file, line_factor

# Letters are loaded large and scaled down, so they stay sharp when zooming in.
CANVAS_FONT_SIZE = 40
WINDOW_FONT_SIZE = 16

# How much taller DearPyGUI counts a letter size than Pillow does, for each font.
_SIZE_FACTORS = {name: line_factor(name) for name in FONTS}


class Painter:
    # Paint on one drawlist.
    def __init__(self, drawlist: str):
        self.drawlist = drawlist
        self._textures: dict[object, tuple[int, int, int] | str] = {}
        self._registry = dpg.add_texture_registry()
        # The texture of the film that plays, and its numbers.
        self._film: tuple[tuple[int, int, int], array] | None = None
        self._fonts: dict[str, int] = {}
        self._load_fonts()

    # Use the measured font for drawing too, so words are as wide as the layout thinks.
    def _load_fonts(self) -> None:
        path = font_file()
        if path is None:
            return
        with dpg.font_registry():
            self._canvas_font = dpg.add_font(path, CANVAS_FONT_SIZE)
            # The other fonts belong to single words, not to the whole canvas.
            self._fonts = {name: dpg.add_font(font_file(name), CANVAS_FONT_SIZE) for name in FONTS[1:]}
            window_font = dpg.add_font(path, WINDOW_FONT_SIZE)
        dpg.bind_font(window_font)

    # Attach the canvas font once the drawlist exists.
    def attach(self) -> None:
        if hasattr(self, "_canvas_font"):
            dpg.bind_item_font(self.drawlist, self._canvas_font)

    # Draw a small picture of lines and words on another drawlist.
    def paint_sample(self, drawlist: str, ops: list) -> None:
        dpg.delete_item(drawlist, children_only=True)
        if hasattr(self, "_canvas_font"):
            dpg.bind_item_font(drawlist, self._canvas_font)
        for op in ops:
            self._paint_shape(op, drawlist)

    # Replace everything on the drawlist with the given shapes.
    def paint(self, ops: list, film: array | None = None) -> None:
        dpg.delete_item(self.drawlist, children_only=True)
        used = set()
        for op in ops:
            if isinstance(op, Picture):
                used.add(op.key)
                if op.key[0] == "film":
                    self._make_film(op.key, film)
                self._paint_picture(op)
            else:
                self._paint_shape(op, self.drawlist)
        # Free pictures that are no longer on screen, including old versions of changed files.
        for key in [key for key in self._textures if key not in used]:
            texture = self._textures.pop(key)
            if self._film is not None and texture == self._film[0]:
                self._film = None
            if isinstance(texture, tuple):
                dpg.delete_item(texture[0])

    # Make the place for the pictures of a film, once for each size.
    def _make_film(self, key: tuple, picture: array | None) -> None:
        if key not in self._textures:
            _name, width, height = key
            dots = array("f", picture) if picture is not None else array("f", bytes(width * height * 16))
            item = dpg.add_raw_texture(width, height, dots, format=dpg.mvFormat_Float_rgba, parent=self._registry)
            self._textures[key] = (item, width, height)
            self._film = (self._textures[key], dots)
        elif picture is not None:
            self.show_film(picture)

    # Show the next picture of a film. The window reads the same numbers again for each frame, so they are only overwritten.
    def show_film(self, picture: array | None) -> None:
        if self._film is not None and picture is not None and len(picture) == len(self._film[1]):
            self._film[1][:] = picture

    # Draw one box, word, line or arrow head.
    def _paint_shape(self, op: Box | Words | Line | Ball | Head, drawlist: str) -> None:
        if isinstance(op, Box):
            dpg.draw_rectangle((op.x1, op.y1), (op.x2, op.y2), color=op.border, fill=op.fill, thickness=op.thickness, parent=drawlist)
        elif isinstance(op, Words):
            item = dpg.draw_text((op.x, op.y), op.text, color=op.color, size=op.size * _SIZE_FACTORS[op.font], parent=drawlist)
            if op.font in self._fonts:
                dpg.bind_item_font(item, self._fonts[op.font])
        elif isinstance(op, Line):
            dpg.draw_line((op.x1, op.y1), (op.x2, op.y2), color=op.color, thickness=op.thickness, parent=drawlist)
        elif isinstance(op, Area):
            dpg.draw_polygon([list(point) for point in (*op.points, op.points[0])], color=op.color, fill=op.color, thickness=1, parent=drawlist)
        elif isinstance(op, Ball):
            dpg.draw_circle((op.x, op.y), op.size, color=op.fill, fill=op.fill, parent=drawlist)
            if op.ring is not None:
                dpg.draw_circle((op.x, op.y), op.size + 3, color=op.ring, thickness=2, parent=drawlist)
        elif isinstance(op, Head):
            dpg.draw_triangle((op.x1, op.y1), (op.x2, op.y2), (op.x3, op.y3), color=op.color, fill=op.fill or op.color, parent=drawlist)

    # Load a picture once, or remember why it cannot be shown.
    def _texture(self, picture: Picture) -> tuple[int, int, int] | str:
        if picture.key not in self._textures:
            path = Path(picture.path)
            pixels, width, height, reason = decode_image_for_card(path.parent, path.name, "file")
            if pixels is None:
                self._textures[picture.key] = "\n".join(image_fallback_lines(reason))
            else:
                item = dpg.add_static_texture(width, height, pixels, parent=self._registry)
                self._textures[picture.key] = (item, width, height)
        return self._textures[picture.key]

    # Draw a picture so it fills its box, or the reason why not.
    def _paint_picture(self, picture: Picture) -> None:
        texture = self._texture(picture)
        if isinstance(texture, str):
            left, top, right, bottom = picture.clip or (picture.x1, picture.y1, picture.x2, picture.y2)
            # Small text only where there is room for it.
            if right - left > 150 and bottom - top > 34:
                dpg.draw_text((left + 6, top + 2), texture, color=(240, 170, 120, 255), size=14, parent=self.drawlist)
            return
        item, width, height = texture
        if picture.whole:
            picture = fit_picture(picture, width, height)
        uv = cover_uv(width, height, picture.x2 - picture.x1, picture.y2 - picture.y1)
        if uv is None:
            return
        shown = replace(picture, uv=uv, clip=None)
        if picture.clip is not None:
            shown = cut_picture(shown, picture.clip)
        if shown is not None:
            dpg.draw_image(
                item, (shown.x1, shown.y1), (shown.x2, shown.y2), uv_min=shown.uv[:2], uv_max=shown.uv[2:], parent=self.drawlist
            )
