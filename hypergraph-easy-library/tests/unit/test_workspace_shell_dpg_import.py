import importlib
import sys


# Check that pure shell modules can be imported without pulling in DearPyGUI.
def test_pure_shell_modules_do_not_import_dearpygui():
    for name in ["workspace_shell_dpg", "workspace_shell_dpg.camera"]:
        if name in sys.modules:
            del sys.modules[name]
    importlib.import_module("workspace_shell_dpg.camera")
    assert "dearpygui" not in sys.modules
