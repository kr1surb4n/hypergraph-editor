# Turns mouse and wheel into selections, gestures and commands. No window code here.

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from workspace_shell_dpg.class_cards import CLASS
from workspace_shell_dpg.gestures import DragGesture, ResizeGesture
from workspace_shell_dpg.hittest import hit_test, hit_test_resize_handle, select_many, select_only, toggle_selection
from workspace_shell_dpg.menu import add_drawing_command, collapse_command, remove_command, set_portal_projection_command
from workspace_shell_dpg.piece_cards import PIECES
from workspace_shell_dpg.portal_projection import get_portal_projection, portal_inner_rect, zoom_portal_camera_around_point
from workspace_shell_dpg.rows import HEADER_H, row_height, spans
from workspace_shell_dpg.sketches import DRAWING, LEAST_SIDE, SHAPES, drawn, kept_sketch, sketch_of, touches
from workspace_shell_dpg.scene import Placed, Scene, SceneCard, is_canvas_link, scrolls
from workspace_shell_dpg.scene_state import MIN_CARD_H, MIN_CARD_W
from workspace_shell_dpg.scrolling import NOTCH, Scrolled
from workspace_shell_dpg.session import MAX_ZOOM, MIN_ZOOM, CanvasSession

LEFT, RIGHT, MIDDLE = 0, 1, 2

# A press that moves less than this many pixels is a click.
CLICK_SLOP = 3.0

# After a link was followed the left button rests this long, in seconds, for those who double-click by habit.
REST_AFTER_LINK = 0.5

# One notch of the wheel.
WHEEL_STEP = 1.1
# In a list, one notch goes this many rows further.
WHEEL_ROWS = 3


@dataclass
class Request:
    # Something only the window can do: show a menu or an editor.
    kind: str
    card: SceneCard | None = None
    # Where on the canvas it was asked for.
    place: tuple[float, float] = (0.0, 0.0)
    # The card inside an open portal that was pointed at, if any, and the folder it lives in.
    inside: SceneCard | None = None
    inside_folder: Path | None = None


@dataclass
class LookPoint:
    # A point inside an open portal.
    portal: SceneCard
    # The inner area's corner on the main canvas.
    corner: tuple[float, float]
    # The same point on the canvas seen through the portal.
    place: tuple[float, float]
    scene: Scene | None
    folder: Path | None


class CanvasInput:
    # Watch one session's canvas.
    def __init__(self, session: CanvasSession):
        self.session = session
        # When a link was followed last, on the session's clock.
        self._followed = float("-inf")
        # What the mouse draws with now, or None, and how the next drawing looks.
        self.tool: str | None = None
        self.style: dict[str, Any] = {}
        # Two cards between which an arrow was drawn, for which the window asks a word.
        self.wants_relation: tuple[str, str] | None = None
        self._forget()

    # Take a tool for drawing into the hand, or with None only choose and move.
    def take_tool(self, tool: str | None) -> None:
        self.cancel()
        self.tool = tool if self.session.perspective == "canvas" else None

    # Show what is being drawn right now.
    @property
    def sketching(self) -> Placed | None:
        if self._path is None or self.tool not in SHAPES or not self._moved:
            return None
        x, y, w, h, sketch = drawn(self.tool, self._path, self.style, self._straight, self.session.camera.zoom)
        color = self.style.get("color")
        card = SceneCard("new", x, y, w, h, kind=DRAWING, extra={DRAWING: kept_sketch(sketch), **({"color": color} if color else {})})
        return Placed(card, x, y, w, h)

    # Finish what was drawn.
    def _end_path(self, x: float, y: float) -> None:
        path, tool, straight, moved, start = self._path, self.tool, self._straight, self._moved, self._start
        self._forget()
        session = self.session
        if not moved:
            # A click with a tool chooses, as without one. The eraser takes away what it touches.
            if tool == "eraser":
                self._erase([*path, path[0]])
            elif tool != "pen":
                select_only(session.scene, self._hit(x, y))
            return
        if tool == "eraser":
            self._erase(path)
            return
        if tool == "arrow":
            one, other = self._hit(*start), self._hit(x, y)
            if one is not None and other is not None and one != other:
                # Between two things it holds on to both.
                select_only(session.scene, one)
                toggle_selection(session.scene, other)
                self.wants_relation, self.tool = (one, other), None
                return
        left, top, wide, high, sketch = drawn(tool, path, self.style, straight, session.camera.zoom)
        command = add_drawing_command(left, top, wide, high, sketch, self.style.get("color"))
        if session.run(command).ok:
            # The pen goes on, and other tools are for one drawing.
            select_only(session.scene, command.payload["placement_id"] if tool != "pen" else None)
            self.tool = tool if tool == "pen" else None

    # Take away the drawings along a path, all in one step.
    def _erase(self, path: list[tuple[float, float]]) -> None:
        session, zoom, gone = self.session, self.session.camera.zoom, []
        points = []
        for (x1, y1), (x2, y2) in zip(path, path[1:]):
            steps = max(1, min(500, int(max(abs(x2 - x1), abs(y2 - y1)) * zoom / 4)))
            points += [(x1 + (x2 - x1) * at / steps, y1 + (y2 - y1) * at / steps) for at in range(steps + 1)]
        for placed in session.scene.layout():
            sketch, box = sketch_of(placed.card), (placed.x, placed.y, placed.w, placed.h)
            if sketch is not None and any(touches(sketch, box, *point, zoom, bool(placed.card.note_text)) for point in points):
                gone.append(placed.card.placement_id)
        if gone:
            session.run(remove_command(gone))

    # Drop whatever gesture was running.
    def _forget(self) -> None:
        # While something is drawn: the way of the mouse on the canvas, and whether Shift is held.
        self._path: list[tuple[float, float]] | None = None
        self._straight = False
        self._generation = self.session.generation
        self._start = (0.0, 0.0)
        self._gesture: DragGesture | ResizeGesture | None = None
        self._clicked: str | None = None
        self._pan_from: tuple[float, float] | None = None
        self._inner_pan: tuple[str, float, float] | None = None
        self._moved = False
        # While the bar of a card that scrolls is dragged: the card, which bar, and where the pointer was last.
        self._bar: tuple[Scrolled, int, float] | None = None
        # While a control of a film is held: the card, which one, and how far along it the pointer is.
        self._control: tuple[SceneCard, str, float] | None = None
        # While a rectangle is drawn: the cards that were chosen before and stay chosen.
        self._band_keeps: list[str] | None = None
        self._pointer = (0.0, 0.0)

    # Say which control is held, on which card, and how far along: a bar shows it before it is let go.
    @property
    def held(self) -> tuple[str, str, float] | None:
        return (self._control[0].placement_id, *self._control[1:]) if self._control is not None else None

    # Give the rectangle that is being drawn on screen, or None.
    @property
    def band(self) -> tuple[float, float, float, float] | None:
        if self._band_keeps is None or not self._moved:
            return None
        (x1, y1), (x2, y2) = self._start, self._pointer
        return (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))

    # Choose what the rectangle touches. An open group counts only as a whole.
    def _choose_in_band(self) -> None:
        scene, camera = self.session.scene, self.session.camera
        x1, y1, x2, y2 = self.band
        left, top = camera.screen_to_world(x1, y1)
        right, bottom = camera.screen_to_world(x2, y2)
        found, inside = [], set()
        for placed in scene.layout():
            card = placed.card
            if card.ends is not None:
                continue
            ends = (placed.x + placed.w, placed.y + placed.h)
            if card.members is not None and not card.collapsed:
                if left <= placed.x and top <= placed.y and ends[0] <= right and ends[1] <= bottom:
                    found.append(placed)
                    # The group stands for everything in it.
                    inside.update(scene.with_members(card.members))
            elif placed.x < right and left < ends[0] and placed.y < bottom and top < ends[1]:
                found.append(placed)
        # In reading order, so that the first card is the one at the top left.
        found.sort(key=lambda placed: (placed.y, placed.x))
        names = [placed.card.placement_id for placed in found if placed.card.placement_id not in inside]
        select_many(scene, list(dict.fromkeys([*self._band_keeps, *names])))

    # Report whether the canvas changed under a running gesture, and drop it if so.
    def _is_stale(self) -> bool:
        if self._generation == self.session.generation:
            return False
        self._forget()
        return True

    # Say whether a link was followed a moment ago, so that a click now still belongs to the canvas before.
    def _just_followed(self) -> bool:
        return self.session.clock() - self._followed < REST_AFTER_LINK

    # Report whether a mouse button is doing something right now.
    @property
    def busy(self) -> bool:
        return self._gesture is not None or self._pan_from is not None or self._inner_pan is not None or self._band_keeps is not None or self._bar is not None or self._path is not None or self._control is not None

    # Find the card under a point. The titles above rows cover what is scrolled behind them.
    def _hit(self, x: float, y: float) -> str | None:
        if self.session.in_rows and y < HEADER_H:
            return None
        return hit_test(self.session.scene, self.session.camera, x, y)

    # Find what an open portal shows under the pointer, or None when there is no open portal on top.
    def look_at(self, x: float, y: float) -> LookPoint | None:
        session = self.session
        card = session.scene.find_card(self._hit(x, y))
        # Everywhere but on the canvas a portal is only a name.
        if card is None or card.kind != "portal" or session.scene.perspective != "canvas":
            return None
        projection = get_portal_projection(card)
        wx, wy = session.camera.screen_to_world(x, y)
        left, top, wide, tall = portal_inner_rect(*session.scene.bounds(card.placement_id))
        if not projection["open"] or not (left <= wx < left + wide and top <= wy < top + tall):
            return None
        look = session.look_inside(card)
        place = (
            (wx - left - projection["pan_x"]) / projection["zoom"],
            (wy - top - projection["pan_y"]) / projection["zoom"],
        )
        return LookPoint(card, (left, top), place, look.scene, look.folder)

    # Handle a mouse button going down. Adding means Ctrl is held, band means Shift is.
    def press(self, button: int, x: float, y: float, adding: bool = False, band: bool = False) -> Request | None:
        session = self.session
        self.cancel()
        self._forget()
        self._start = (x, y)
        if button == MIDDLE:
            self._pan_from = (session.camera.pan_x, session.camera.pan_y)
            return None
        hit = self._hit(x, y)
        if button == RIGHT:
            return self._ask_for_menu(hit, x, y)
        if button != LEFT or self._just_followed():
            return None
        self.wants_relation = None
        if self.tool is not None and not session.in_rows:
            place = session.camera.screen_to_world(x, y)
            if self.tool == "text":
                self.tool = None
                return Request("write_here", place=place)
            self._path, self._straight = [place], band
            return None
        # A click on the title of a column sorts the table by it.
        if session.in_rows and y < HEADER_H:
            if session.perspective == "table":
                session.sort_by(next((key for key, _title, left, wide in spans("table", session.view[0], session.scene.view) if x < left + wide), "name"))
            return None
        # Shift draws a rectangle from anywhere, Ctrl adds with one from an empty place.
        if band or (adding and hit is None):
            self._band_keeps = session.scene.selected_ids() if adding else []
            self._clicked = hit
            return None
        if adding and hit is not None:
            toggle_selection(session.scene, hit)
            return None

        # Rows have no places of their own, so there is nothing to drag.
        if session.in_rows and hit is not None:
            select_only(session.scene, hit)
            return None

        # The corner handle wins over everything else on the card.
        handle = hit_test_resize_handle(session.scene, session.camera, x, y)
        if handle is not None:
            select_only(session.scene, handle)
            thin = session.scene.card_by_id(handle).kind == DRAWING
            self._gesture = ResizeGesture(session.scene, session.camera, handle, x, y, min_w=LEAST_SIDE if thin else MIN_CARD_W, min_h=LEAST_SIDE if thin else MIN_CARD_H)
            return None

        # So do the controls of films and sounds.
        card = session.scene.find_card(hit)
        control = session.control_under(card, x, y) if card is not None else None
        if control is not None:
            select_only(session.scene, hit)
            self._control = (card, control[0], control[1])
            return None

        # The bars of a card that scrolls lie on the card, so they come before it.
        place = self._scrolled_at(hit)
        way = place.bar_at(x, y) if place is not None else None
        if way is not None:
            self._bar = (place, way, (x, y)[way])
            return None

        # Inside an open portal the drag moves what is inside.
        look = self.look_at(x, y)
        if look is not None:
            select_only(session.scene, look.portal.placement_id)
            projection = get_portal_projection(look.portal)
            self._inner_pan = (look.portal.placement_id, projection["pan_x"], projection["pan_y"])
            return None

        if hit is None:
            select_only(session.scene, None)
            self._pan_from = (session.camera.pan_x, session.camera.pan_y)
            return None
        # Pressing a card that is already chosen may start dragging the whole selection.
        if not session.scene.card_by_id(hit).selected:
            select_only(session.scene, hit)
        self._clicked = hit
        self._gesture = DragGesture(session.scene, session.camera, hit, x, y, session.scene.selected_ids())
        return None

    # Choose the right menu for a place, keeping a selection that was hit.
    def _ask_for_menu(self, hit: str | None, x: float, y: float) -> Request:
        session = self.session
        place = session.camera.screen_to_world(x, y)
        if hit is None:
            select_only(session.scene, None)
            return Request("canvas_menu", place=place)
        card = session.scene.card_by_id(hit)
        if not card.selected:
            select_only(session.scene, hit)
        request = Request("card_menu", card, place)
        look = self.look_at(x, y)
        if look is not None and look.scene is not None:
            # Find the card seen through the portal at this very point.
            for placed in reversed(look.scene.layout()):
                px, py = look.place
                # A relation belongs to its canvas; only the things it joins can be used elsewhere.
                if placed.card.ends is not None:
                    continue
                if placed.x <= px <= placed.x + placed.w and placed.y <= py <= placed.y + placed.h:
                    request.inside, request.inside_folder = placed.card, look.folder
                    break
        return request

    # Follow the pointer. Say whether anything needs to be drawn again.
    def move(self, x: float, y: float) -> bool:
        if self._is_stale() or not self.busy:
            return False
        dx, dy = x - self._start[0], y - self._start[1]
        if not self._moved and max(abs(dx), abs(dy)) < CLICK_SLOP:
            return False
        self._moved = True
        if self._path is not None:
            place = self.session.camera.screen_to_world(x, y)
            if self.tool in ("pen", "eraser"):
                if place != self._path[-1]:
                    self._path.append(place)
            else:
                self._path = [self._path[0], place]
            return True
        if self._control is not None:
            card, name, _share = self._control
            self._control = (card, name, self.session.share_at(card, name, x))
            return True
        if self._bar is not None:
            place, way, last = self._bar
            place.drag(way, (x, y)[way] - last)
            self._bar = (place, way, (x, y)[way])
            return True
        if self._band_keeps is not None:
            self._pointer = (x, y)
            self._choose_in_band()
            return True
        camera = self.session.camera
        if self._gesture is not None:
            self._gesture.move(x, y)
        elif self._pan_from is not None:
            camera.pan_x, camera.pan_y = self._pan_from[0] + dx, self._pan_from[1] + dy
            self.session.settle(*self.session.view)
        elif self._inner_pan is not None:
            name, pan_x, pan_y = self._inner_pan
            # The inside moves in steps of one gesture, which undo treats as a single step.
            self.session.run(
                set_portal_projection_command(name, pan_x=pan_x + dx / camera.zoom, pan_y=pan_y + dy / camera.zoom)
            )
        return True

    # Handle a mouse button going up: finish the gesture, or treat it as a click.
    def release(self, button: int, x: float, y: float) -> None:
        if self._is_stale() or button not in (LEFT, MIDDLE):
            return
        self.move(x, y)
        if self._path is not None:
            self._end_path(x, y)
            return
        control = self._control
        if control is not None:
            # Going to a place starts the programs again, so it is done once, at the end.
            self._forget()
            self.session.use_control(*control)
            return
        gesture, clicked, moved, band = self._gesture, self._clicked, self._moved, self._band_keeps
        self._forget()
        if band is not None:
            # Shift+click without a rectangle adds one card, like Ctrl+click.
            if not moved and clicked is not None:
                # In rows it takes everything in between too, as lists do everywhere.
                if self.session.in_rows:
                    self.session.choose_up_to(clicked)
                else:
                    toggle_selection(self.session.scene, clicked)
            return
        if gesture is None:
            return
        if moved:
            command = gesture.end(x, y)
            if command is not None:
                self.session.run(command)
            return
        gesture.cancel()
        # A plain click on one of several chosen cards chooses just that one.
        if clicked is not None:
            select_only(self.session.scene, clicked)
            card = self.session.scene.card_by_id(clicked)
            # So is the tag of a relation to another canvas.
            if card.away and self.session.follow_tag(card, *self.session.view):
                self._followed = self.session.clock()
            # A link is there to be followed.
            if is_canvas_link(card) and self.session.enter_card(card):
                self._followed = self.session.clock()

    # Drop a running gesture and put its preview back.
    def cancel(self) -> None:
        if self._gesture is not None:
            self._gesture.cancel()
        self._forget()

    # Do the natural thing for the card under a double-click.
    def double_click(self, x: float, y: float) -> Request | None:
        self.cancel()
        session = self.session
        # Two quick strokes are two strokes.
        if self._just_followed() or self.tool is not None:
            return None
        card = session.scene.find_card(self._hit(x, y))
        if card is None:
            return None
        # Two quick clicks on a control were two clicks.
        if session.control_under(card, x, y) is not None:
            return None
        if card.kind == "relation":
            return Request("rename", card)
        # What a running program waits for is an answer.
        if session.hears(card):
            return Request("send_line", card)
        if card.kind == DRAWING:
            return Request("write_in", card)
        if card.kind == "command":
            return Request("edit_command", card)
        if card.kind == CLASS:
            return Request("edit_class", card, session.camera.screen_to_world(x, y))
        if card.kind == PIECES:
            return Request("edit_piece", card, session.camera.screen_to_world(x, y))
        if card.kind == "group" and session.in_rows:
            session.enter_card(card)
        elif card.kind == "group":
            session.run(collapse_command(card.placement_id, not card.collapsed))
        elif card.kind == "note":
            return Request("edit_note", card)
        elif card.kind in ("folder", "portal"):
            session.enter_card(card)
        elif card.leads_to is not None:
            return Request("follow_link", card)
        elif session.reel_of(card) is not None:
            session.play_or_pause(card)
        elif card.kind == "file":
            return Request("edit_text", card)
        return None

    # Give the place inside a card that scrolls and was drawn, or None.
    def _scrolled_at(self, hit: str | None) -> Scrolled | None:
        card = self.session.scene.find_card(hit) if hit is not None and self.session.perspective == "canvas" else None
        return self.session.scrolled.get(hit) if card is not None and scrolls(card) else None

    # Scroll the card under the pointer when it does that. Otherwise zoom around the pointer, inside a portal when there is one.
    def wheel(self, x: float, y: float, up: bool, aside: bool = False, zoom: bool = False) -> None:
        session, camera = self.session, self.session.camera
        if session.in_rows:
            session.scroll(WHEEL_ROWS * row_height(session.scene) * (1 if up else -1))
            return
        place = None if zoom else self._scrolled_at(self._hit(x, y))
        if place is not None:
            by = -NOTCH if up else NOTCH
            place.go(by if aside else 0.0, 0.0 if aside else by)
            return
        factor = WHEEL_STEP if up else 1 / WHEEL_STEP
        look = self.look_at(x, y)
        if look is not None:
            projection = get_portal_projection(look.portal)
            wx, wy = camera.screen_to_world(x, y)
            pan_x, pan_y, zoom = zoom_portal_camera_around_point(
                projection["pan_x"],
                projection["pan_y"],
                projection["zoom"],
                cursor_x=wx,
                cursor_y=wy,
                inner_origin_x=look.corner[0],
                inner_origin_y=look.corner[1],
                factor=factor,
            )
            session.run(set_portal_projection_command(look.portal.placement_id, pan_x=pan_x, pan_y=pan_y, zoom=zoom))
            return
        wx, wy = camera.screen_to_world(x, y)
        # A view that Fit made smaller than the limit may stay small, but not shrink further.
        lowest = min(MIN_ZOOM, camera.zoom)
        camera.zoom = max(lowest, min(MAX_ZOOM, camera.zoom * factor))
        camera.pan_x, camera.pan_y = x - wx * camera.zoom, y - wy * camera.zoom
