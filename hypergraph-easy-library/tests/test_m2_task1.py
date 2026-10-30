import tempfile, pathlib, uuid
from hypergraph_easy.canvas import Canvas
from hypergraph_easy.store import save

# M2 Task 1 test: the editor package imports and a viewport can be created.

def test_editor_imports():
    import editor.window
    assert hasattr(editor.window, "draw_element")
    assert hasattr(editor.window, "open_canvas")

def test_viewport_creates():
    from editor.window import _build_viewport
    ctx, vp = _build_viewport()
    assert ctx is not None
    assert vp is not None
