import sys


# Check that importing workspace_core does not pull in DPG or legacy editor modules.
def test_workspace_core_import_has_no_dpg_or_legacy_side_effects():
    before = set(sys.modules)
    import workspace_core  # noqa: F401

    after = set(sys.modules)
    added = after - before
    assert "dearpygui" not in added
    assert "editor.window" not in added
    assert "workspace_core" in sys.modules


# Check that the intended stable public imports are available from workspace_core.
def test_workspace_core_public_imports():
    from workspace_core import (
        ActionDescriptor,
        Dispatcher,
        RepresentationContext,
        RepresentationRegistry,
        RepresentationSpec,
        set_representation_command,
    )
    from workspace_core.commands import Command, CommandScope

    assert Dispatcher is not None
    assert Command is not None
    assert CommandScope is not None
    assert ActionDescriptor is not None
    assert RepresentationContext is not None
    assert RepresentationRegistry is not None
    assert RepresentationSpec is not None
    assert set_representation_command is not None
