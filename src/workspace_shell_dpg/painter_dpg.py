# Puts the display list on a DearPyGUI drawlist and looks after fonts and picture textures.

from __future__ import annotations

from pathlib import Path

import dearpygui.dearpygui as dpg

from workspace_shell_dpg.drawing import Box, Head, Line, Picture, Words, cut_picture
from workspace_shell_dpg.image_preview import cover_uv, decode_image_for_card, image_fallback_lines
from workspace_shell_dpg.text_layout import ScaledFont, font_file

# Letters are loaded large and scaled down, so they stay sharp when zooming in.
CANVAS_FONT_SIZE = 40
WINDOW_FONT_SIZE = 16

# How much taller DearPyGUI counts a letter size than Pillow does.
_SIZE_FACTOR = sum(ScaledFont(1000).getmetrics()) / 1000


class Painter:
    # Paint on one drawlist.
    def __init__(self, drawlist: str):
        self.drawlist = drawlist
        self._textures: dict[object, tuple[int, int, int] | str] = {}
        self._registry = dpg.add_texture_registry()
        self._load_fonts()

    # Use the measured font for drawing too, so words are as wide as the layout thinks.
    def _load_fonts(self) -> None:
        path = font_file()
        if path is None:
            return
        with dpg.font_registry():
            self._canvas_font = dpg.add_font(path, CANVAS_FONT_SIZE)
            window_font = dpg.add_font(path, WINDOW_FONT_SIZE)
        dpg.bind_font(window_font)

    # Attach the canvas font once the drawlist exists.
    def attach(self) -> None:
        if hasattr(self, "_canvas_font"):
            dpg.bind_item_font(self.drawlist, self._canvas_font)

    # Replace everything on the drawlist with the given shapes.
    def paint(self, ops: list) -> None:
        dpg.delete_item(self.drawlist, children_only=True)
        used = set()
        for op in ops:
            if isinstance(op, Box):
                dpg.draw_rectangle(
                    (op.x1, op.y1), (op.x2, op.y2), color=op.border, fill=op.fill, thickness=op.thickness, parent=self.drawlist
                )
            elif isinstance(op, Words):
                dpg.draw_text((op.x, op.y), op.text, color=op.color, size=op.size * _SIZE_FACTOR, parent=self.drawlist)
            elif isinstance(op, Line):
                dpg.draw_line((op.x1, op.y1), (op.x2, op.y2), color=op.color, thickness=op.thickness, parent=self.drawlist)
            elif isinstance(op, Head):
                dpg.draw_triangle(
                    (op.x1, op.y1), (op.x2, op.y2), (op.x3, op.y3), color=op.color, fill=op.color, parent=self.drawlist
                )
            elif isinstance(op, Picture):
                used.add(op.key)
                self._paint_picture(op)
        # Free pictures that are no longer on screen, including old versions of changed files.
        for key in [key for key in self._textures if key not in used]:
            texture = self._textures.pop(key)
            if isinstance(texture, tuple):
                dpg.delete_item(texture[0])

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
        uv = cover_uv(width, height, picture.x2 - picture.x1, picture.y2 - picture.y1)
        if uv is None:
            return
        shown = Picture(picture.key, picture.path, picture.x1, picture.y1, picture.x2, picture.y2, uv)
        if picture.clip is not None:
            shown = cut_picture(shown, picture.clip)
        if shown is not None:
            dpg.draw_image(
                item, (shown.x1, shown.y1), (shown.x2, shown.y2), uv_min=shown.uv[:2], uv_max=shown.uv[2:], parent=self.drawlist
            )
