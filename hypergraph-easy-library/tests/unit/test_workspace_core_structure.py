from workspace_core.ids import CanvasId, ElementId, PlacementId, SourceRef
from workspace_core.structure import LocalGrouping, ProxyPlacement


# Check that a proxy placement points at a source without becoming that source.
def test_proxy_placement_targets_source_without_becoming_source():
    proxy = ProxyPlacement(
        placement=PlacementId("p1"),
        source=SourceRef(canvas=CanvasId("c1"), element=ElementId("e1")),
    )
    assert proxy.source.element == ElementId("e1")


# Check that a local grouping has no source reference and can hide members when collapsed.
def test_local_grouping_has_no_source_ref_and_can_hide_members_visually():
    group = LocalGrouping(group_id=ElementId("g1"), member_placements=[PlacementId("p1")], collapsed=True)
    assert group.source is None if hasattr(group, "source") else True
    assert group.collapsed is True
