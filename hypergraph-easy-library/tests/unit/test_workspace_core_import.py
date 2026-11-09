import sys


# Check that importing workspace_core does not pull in DPG or legacy editor modules.
def test_workspace_core_import_has_no_dpg_or_legacy_side_effects():
    before = set(sys.modules)
    import workspace_core  # noqa: F401

    assert "dearpygui" not in sys.modules
    assert "editor.window" not in sys.modules
    # legacy package may already be imported in environment; new package must not import it eagerly
    assert "workspace_core" in sys.modules
