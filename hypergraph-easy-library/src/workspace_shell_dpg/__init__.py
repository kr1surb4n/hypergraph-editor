# A new DearPyGUI drawlist canvas shell that stays separate from the legacy editor.

from workspace_shell_dpg.camera import Camera
from workspace_shell_dpg.folder_scene import build_folder_scene
from workspace_shell_dpg.gestures import DragGesture
from workspace_shell_dpg.hittest import hit_test, select_only
from workspace_shell_dpg.menu import MenuModel, build_context_menu
from workspace_shell_dpg.persistence import load_shell_canvas, save_shell_canvas
from workspace_shell_dpg.representation_defaults import FALLBACK_SPEC, VIRTUAL_NOTE_SPEC, default_registry
from workspace_shell_dpg.scene import Scene, SceneCard

__all__ = [
    "FALLBACK_SPEC",
    "Camera",
    "DragGesture",
    "MenuModel",
    "Scene",
    "SceneCard",
    "VIRTUAL_NOTE_SPEC",
    "build_context_menu",
    "build_folder_scene",
    "default_registry",
    "hit_test",
    "load_shell_canvas",
    "save_shell_canvas",
    "select_only",
]
