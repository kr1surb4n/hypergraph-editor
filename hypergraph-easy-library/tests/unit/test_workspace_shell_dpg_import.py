import importlib
import sys


# Check that pure shell modules can be imported without pulling in DearPyGUI.
def test_pure_shell_modules_do_not_import_dearpygui():
    for name in ["workspace_shell_dpg", "workspace_shell_dpg.camera"]:
        if name in sys.modules:
            del sys.modules[name]
    before = set(sys.modules)
    importlib.import_module("workspace_shell_dpg.camera")
    added = set(sys.modules) - before
    assert "dearpygui" not in added
    assert "workspace_shell_dpg.camera" in sys.modules


# Check that the menu and representation default modules stay free of DearPyGUI.
def test_pure_menu_modules_do_not_import_dearpygui():
    for name in ["workspace_shell_dpg.menu", "workspace_shell_dpg.representation_defaults"]:
        sys.modules.pop(name, None)
    before = set(sys.modules)
    importlib.import_module("workspace_shell_dpg.menu")
    importlib.import_module("workspace_shell_dpg.representation_defaults")
    added = set(sys.modules) - before
    assert "dearpygui" not in added
    assert "workspace_shell_dpg.menu" in sys.modules
    assert "workspace_shell_dpg.representation_defaults" in sys.modules
