import sys

from workspace_core.ids import CanvasId, ElementId, SourceRef


# Check that a canvas document stores its identity, source, and defaults.
def test_canvas_document_fields_exist():
    from workspace_core.canvas import CanvasDocument

    document = CanvasDocument(
        canvas_id="canvas-1",
        source=SourceRef(canvas=CanvasId("home"), element=ElementId("root")),
    )

    assert document.canvas_id == "canvas-1"
    assert document.source == SourceRef(canvas=CanvasId("home"), element=ElementId("root"))
    assert document.title == ""
    assert document.extensions is None


# Check that a portal placement is distinct and carries mode and mutability placeholders.
def test_portal_placement_distinct_and_has_mode_and_mutability_placeholder():
    from workspace_core.canvas import PortalPlacement, ProxyReference

    portal = PortalPlacement(
        placement_id="portal-1",
        target="canvas://target",
        mode="open_in_place",
    )

    assert not isinstance(portal, ProxyReference)
    assert portal.mode in {"enter", "open_in_place"}
    assert portal.mutability == "read_only_linked"
    assert portal.target == "canvas://target"


# Check that a proxy reference is distinct from a portal and keeps its own fields.
def test_proxy_reference_distinct_from_portal():
    from workspace_core.canvas import PortalPlacement, ProxyReference

    proxy = ProxyReference(
        placement_id="proxy-1",
        target=SourceRef(canvas=CanvasId("source-canvas"), element=ElementId("source-element")),
        label="Source item",
    )

    assert not isinstance(proxy, PortalPlacement)
    assert proxy.placement_id == "proxy-1"
    assert proxy.target == SourceRef(
        canvas=CanvasId("source-canvas"), element=ElementId("source-element")
    )
    assert proxy.label == "Source item"
    assert proxy.mutability == "read_only_linked"


# Check that the core canvas contracts module does not import Dear PyGui.
def test_core_canvas_module_has_no_dearpygui_imports():
    before = set(sys.modules)
    import workspace_core.canvas  # noqa: F401

    after = set(sys.modules)
    added = after - before

    # Importing this pure core module must not pull Dear PyGui into the process.
    assert "dearpygui" not in added
    # The module source itself must stay free of Dear PyGui references.
    with open(workspace_core.canvas.__file__, "r", encoding="utf-8") as handle:
        source = handle.read()
    assert "dearpygui" not in source
