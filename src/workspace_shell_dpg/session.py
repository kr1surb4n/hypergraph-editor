# One open canvas: its folder, cards, history, camera, trail and saving. No window code here.

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from workspace_core.commands import Command, CommandResult
from workspace_core.dispatcher import Dispatcher
from workspace_core.history import History
from workspace_shell_dpg.camera import Camera
from workspace_shell_dpg.folder_scene import build_folder_scene
from workspace_shell_dpg.navigation import breadcrumb_label, portal_target_path_value, resolve_portal_target_folder
from workspace_shell_dpg.persistence import CanvasFile
from workspace_shell_dpg.representation_defaults import default_registry
from workspace_shell_dpg.scene import Scene, SceneCard
from workspace_shell_dpg.scene_state import SceneState

# How long the canvas rests after a change before it is saved, in seconds.
SAVE_DELAY = 0.4

# How many portals deep one can look before having to enter.
MAX_LOOK_DEPTH = 3

# Limits of the zoom, shared by the canvas and the inside of portals.
MIN_ZOOM, MAX_ZOOM = 0.2, 5.0


@dataclass
class Place:
    # One step of the trail: a folder and the name shown for it.
    folder: Path
    label: str


@dataclass
class Look:
    # What a portal shows: the other canvas, or a status that says why there is none.
    scene: Scene | None
    folder: Path | None
    status: str = ""
    # The folders passed on the way here, used to notice loops.
    chain: tuple[Path, ...] = field(default_factory=tuple)


class CanvasSession:
    # Open a folder as a canvas.
    def __init__(self, folder: str | Path, clock: Callable[[], float] = time.monotonic):
        self.clock = clock
        self.registry = default_registry()
        # The last thing worth telling the user, shown at the bottom of the window.
        self.message = ""
        # Grows whenever another canvas is on screen, so running gestures can notice.
        self.generation = 0
        self._cameras: dict[Path, Camera] = {}
        self._open(Path(folder).resolve())
        self.trail = [Place(self.folder, breadcrumb_label(self.folder))]

    # Load one folder and forget everything that belonged to the previous one.
    def _open(self, folder: Path) -> None:
        self.folder = folder
        self.generation += 1
        self._looks: dict[Path, Scene] = {}
        self.preview_cache: dict = {}
        self._file = CanvasFile(folder)
        self._data = self._file.load()
        self._data.scene = build_folder_scene(folder, self._data.scene)
        self.scene = self._data.scene
        if self._file.problem:
            self.message = self._file.problem
        self.history = History()
        self.dispatcher = Dispatcher(SceneState(self.scene), history=self.history)
        self.camera = self._cameras.setdefault(folder, Camera())
        self._changed_at: float | None = None

    # ---- changing ----

    # Run one command. A refusal leaves its reason in the message.
    def run(self, command: Command) -> CommandResult:
        return self._after(self.dispatcher.dispatch(command))

    # Take back the last step.
    def undo(self) -> CommandResult:
        return self._after(self.dispatcher.undo())

    # Bring back the last undone step.
    def redo(self) -> CommandResult:
        return self._after(self.dispatcher.redo())

    # Note that something changed, or why it did not.
    def _after(self, result: CommandResult) -> CommandResult:
        if result.ok:
            self._changed_at = self.clock()
            self.message = ""
        else:
            self.message = result.reason or "That did not work"
        return result

    # ---- saving ----

    # Save when the canvas has rested long enough after the last change.
    def save_if_due(self) -> None:
        if self._changed_at is not None and self.clock() - self._changed_at >= SAVE_DELAY:
            self.flush()

    # Save now if anything changed.
    def flush(self) -> None:
        if self._changed_at is None:
            return
        try:
            kept = self._file.save(self._data)
        except OSError as error:
            # Keep the change waiting, but do not try again on every frame.
            self._changed_at = float("inf")
            self.message = f"Not saved: {error.strerror or error}"
            return
        self._changed_at = None
        if kept is not None:
            self.message = f"Another version of this canvas was on disk. It is kept as {kept.name}"

    # ---- moving between canvases ----

    # Go into a folder. Say why and stay when it is not there.
    def enter(self, folder: str | Path, label: str | None = None) -> bool:
        folder = Path(folder).resolve()
        if not folder.is_dir():
            self.message = f"Folder not found: {folder}"
            return False
        # A folder already on the trail is a way back, so circles do not grow the trail.
        for index, place in enumerate(self.trail):
            if place.folder == folder:
                self.go_to(index)
                return True
        self._leave_for(folder)
        self.trail.append(Place(folder, label or breadcrumb_label(folder)))
        return True

    # Go back to an earlier step of the trail.
    def go_to(self, index: int) -> None:
        if not 0 <= index < len(self.trail) - 1:
            return
        self._leave_for(self.trail[index].folder)
        del self.trail[index + 1 :]

    # Save this canvas and open another one.
    def _leave_for(self, folder: Path) -> None:
        self.message = ""
        self.flush()
        # A failed save must stay visible after the other canvas is open.
        warning = self.message
        self._open(folder)
        self.message = self.message or warning

    # Read the folder again, keeping the arrangement.
    def reload(self) -> None:
        self._leave_for(self.folder)

    # Go where a card leads: into a folder, or through a portal.
    def enter_card(self, card: SceneCard) -> bool:
        if card.kind == "portal":
            target = portal_target_path_value(card.portal)
            if not target:
                self.message = "This portal has no target yet. Right-click it and choose Set target…"
                return False
            return self.enter(resolve_portal_target_folder(self.folder, target))
        if card.kind == "folder" and card.source_path:
            return self.enter(self.folder / card.source_path)
        return False

    # ---- looking into portals ----

    # Find out what a portal shows. The chain names the canvases it is seen through.
    def look_inside(self, card: SceneCard, chain: tuple[Path, ...] | None = None) -> Look:
        chain = chain or (self.folder,)
        target = portal_target_path_value(card.portal)
        if not target:
            return Look(None, None, "No target", chain)
        folder = resolve_portal_target_folder(chain[-1], target)
        if folder in chain:
            return Look(None, folder, f"A loop: {folder.name or folder} is already open around this", chain)
        if len(chain) > MAX_LOOK_DEPTH:
            return Look(None, folder, "Enter to look deeper", chain)
        if not folder.is_dir():
            return Look(None, folder, f"Folder not found: {target}", chain)
        return Look(self.canvas_of(folder), folder, "", (*chain, folder))

    # Read another folder's canvas without changing it, once until the next reload.
    def canvas_of(self, folder: Path) -> Scene:
        if folder not in self._looks:
            self._looks[folder] = build_folder_scene(folder, CanvasFile(folder).load().scene)
        return self._looks[folder]

    # ---- view ----

    # Move and zoom the camera so that everything is on a screen of this size.
    def fit(self, width: float, height: float, margin: float = 40.0) -> None:
        placed = self.scene.layout()
        self.camera.pan_x, self.camera.pan_y, self.camera.zoom = 0.0, 0.0, 1.0
        if not placed:
            return
        left, top = min(p.x for p in placed), min(p.y for p in placed)
        wide = max(1.0, max(p.x + p.w for p in placed) - left)
        tall = max(1.0, max(p.y + p.h for p in placed) - top)
        # Never zoom in beyond life size; a few cards should not fill the wall.
        zoom = min(1.0, (width - 2 * margin) / wide, (height - 2 * margin) / tall)
        self.camera.zoom = max(MIN_ZOOM / 10, zoom)
        self.camera.pan_x = (width - wide * self.camera.zoom) / 2 - left * self.camera.zoom
        self.camera.pan_y = (height - tall * self.camera.zoom) / 2 - top * self.camera.zoom
