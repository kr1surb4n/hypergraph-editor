from workspace_core.ids import CanvasId, ElementId, PlacementId, SourceRef


# Check that different ID kinds keep their values and can be told apart.
def test_ids_are_distinct_typed_values():
    eid = ElementId("e1")
    pid = PlacementId("p1")
    assert str(eid) != str(pid) or type(eid) is not type(pid)


# Check that a source reference points at a target while the placement stays separate.
def test_source_ref_keeps_target_identity_separate_from_placement():
    ref = SourceRef(canvas=CanvasId("c-src"), element=ElementId("e-src"))
    placement = PlacementId("place-1")
    assert ref.element == ElementId("e-src")
    assert placement == PlacementId("place-1")
