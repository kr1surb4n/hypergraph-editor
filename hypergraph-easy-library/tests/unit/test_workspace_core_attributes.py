from workspace_core.attributes import MutabilityAttrs, PresentationAttrs, ViewAttrs


# Check that presentation and view attributes hold local view state values.
def test_presentation_and_view_are_local_view_state():
    p = PresentationAttrs(x=10, y=20, w=100, h=40)
    v = ViewAttrs(representation="path.name")
    assert (p.x, p.y) == (10, 20)
    assert v.representation == "path.name"


# Check that linked data is read-only by default for mutability settings.
def test_mutability_defaults_linked_data_read_only():
    m = MutabilityAttrs()
    assert m.data_writable is False
    assert m.source_location_writable is False
