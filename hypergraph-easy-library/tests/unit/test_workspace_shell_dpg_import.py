import json
import os
import subprocess
import sys
from pathlib import Path

# Find the source folder of the library so a fresh interpreter can import the shell modules.
LIBRARY_SRC = Path(__file__).resolve().parents[2] / "src"


# Import the named modules in a fresh interpreter and report every module that interpreter loaded.
def _loaded_modules_after_import(module_names):
    # The fresh interpreter starts empty, so nothing that other tests loaded can hide a bad import.
    script = (
        "import importlib, json, sys\n"
        f"for name in {list(module_names)!r}:\n"
        "    importlib.import_module(name)\n"
        "print(json.dumps(sorted(sys.modules)))\n"
    )
    # Put the library source folder on the import path of the fresh interpreter.
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([str(LIBRARY_SRC), env.get("PYTHONPATH", "")]).rstrip(os.pathsep)
    result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, env=env)
    assert result.returncode == 0, result.stderr
    return set(json.loads(result.stdout))


# Check that the loaded module names contain no DearPyGUI module at all.
def _dearpygui_modules(loaded):
    return sorted(name for name in loaded if name == "dearpygui" or name.startswith("dearpygui."))


# Check that pure shell modules can be imported without pulling in DearPyGUI.
def test_pure_shell_modules_do_not_import_dearpygui():
    loaded = _loaded_modules_after_import(["workspace_shell_dpg", "workspace_shell_dpg.camera", "workspace_shell_dpg.folder_scene"])

    assert _dearpygui_modules(loaded) == []
    assert "workspace_shell_dpg.camera" in loaded
    assert "workspace_shell_dpg.folder_scene" in loaded


# Check that the menu and representation default modules stay free of DearPyGUI.
def test_pure_menu_modules_do_not_import_dearpygui():
    loaded = _loaded_modules_after_import(["workspace_shell_dpg.menu", "workspace_shell_dpg.representation_defaults"])

    assert _dearpygui_modules(loaded) == []
    assert "workspace_shell_dpg.menu" in loaded
    assert "workspace_shell_dpg.representation_defaults" in loaded


# Check that the shell package exposes the stable minimal public imports for the representation and persistence helpers.
def test_shell_package_public_imports():
    import workspace_shell_dpg as shell

    assert shell.MenuModel is not None
    assert shell.build_context_menu is not None
    assert shell.build_folder_scene is not None
    assert shell.default_registry is not None
    assert shell.FALLBACK_SPEC is not None
    assert shell.VIRTUAL_NOTE_SPEC is not None
    assert shell.save_shell_canvas is not None
    assert shell.load_shell_canvas is not None
