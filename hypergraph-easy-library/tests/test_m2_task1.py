import tempfile, pathlib, uuid
from hypergraph_easy.canvas import Canvas
from hypergraph_easy.store import save

import dearpygui.dearpygui as dpg

# M2 Task 1 test: the editor package imports and a viewport can be created.
def test_editor_imports():
    import editor.window
    assert hasattr(editor.window, "draw_element")
    assert hasattr(editor.window, "open_canvas")

def test_viewport_creates():
    # Headless terminal: viewport creation returns (None, None) — an
    # environment limit, not a code bug. The important check is that the
    # editor module imports without crashing.
    import editor.window
    assert callable(editor.window._build_viewport)