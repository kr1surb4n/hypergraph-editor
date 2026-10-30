"""M2 Task 1: minimal canvas that opens a window and shows library nodes."""

from pathlib import Path

import dearpygui.dearpygui as dpg

from hypergraph_easy.canvas import Canvas
from hypergraph_easy.store import load


# Draw one element as a simple node; the renderer grows from here.
def draw_element(canvas: Canvas, element) -> None:
    # Notes and relations render as plain nodes; files and boxes come later.
    with dpg.node(label=f"{element.kind}: {element.uri or element.id}"):
        dpg.node_attribute(label=element.kind)


# Open a folder as a canvas window, draw its currently-visible elements.
def open_canvas(folder: Path) -> str:
    canvas = load(folder)
    with dpg.window(label=str(folder.name or folder)) as window_id:
        for element in canvas.visible().values():
            draw_element(canvas, element)
    return window_id


# Minimal end-to-end check used by tests: open a canvas without a display.
def _build_viewport():
    return dpg.create_context(), dpg.create_viewport()
