# Flying in the window: buttons, mouse and keys for the 3D picture, and asking for its places.

from __future__ import annotations

import time
from typing import TYPE_CHECKING

import dearpygui.dearpygui as dpg

from workspace_shell_dpg.flight import Flight
from workspace_shell_dpg.kinds import color_of

if TYPE_CHECKING:
    from workspace_shell_dpg.adapter_dpg import ShellWindow

FLIGHT_BAR = "flight_bar"
# The keys that fly while they are held.
_WAYS = {
    dpg.mvKey_W: "forward", dpg.mvKey_Up: "forward", dpg.mvKey_S: "back", dpg.mvKey_Down: "back",
    dpg.mvKey_A: "left", dpg.mvKey_Left: "left", dpg.mvKey_D: "right", dpg.mvKey_Right: "right",
    dpg.mvKey_E: "up", dpg.mvKey_Q: "down",
}  # fmt: skip


class FlightControl:
    # Stands between the window and the flight.
    def __init__(self, window: ShellWindow):
        self.window = window
        self.flight: Flight | None = None
        self._when = 0.0
        # Whether everything still has to be brought into sight.
        self._fresh = True

    # Make the buttons that are shown while flying.
    def build(self) -> None:
        with dpg.group(horizontal=True, tag=FLIGHT_BAR, show=False):
            for label, action in (("Canvas", self.end), ("See all", self.see_all), ("Find", self.find), ("Reload", self.ask)):
                dpg.add_button(label=label, tag=f"flight_{label.lower().replace(' ', '_')}", callback=lambda _s, _a, do: self.window.act(do), user_data=action)

    # Begin to fly, or go back when it is shown already.
    def switch(self) -> None:
        if self.flight is not None:
            self.end()
            return
        session = self.window.session
        self.window.pointer.cancel()
        colours = {key: color for key, kind in session.kinds.items() if (color := color_of(kind)) is not None}
        self.flight, self._fresh, self._when = Flight(colours), True, time.monotonic()
        self.window.show_bar(FLIGHT_BAR)
        self.ask()

    # Ask for the places again, because something may have changed.
    def ask(self) -> None:
        self.window.session.ask_places(self.flight.places)

    # Go back to the canvas.
    def end(self) -> None:
        self.flight = None
        self.window.session.stop_places()
        self.window.show_bar(None)

    # Bring everything into sight.
    def see_all(self) -> None:
        self.flight.see_all(*self.window.canvas_size())

    # List everything, and fly to what is chosen.
    def find(self) -> None:
        entries = self.flight.entries()
        if entries:
            self.window.dialogs.show_list("Fly to", [shown for shown, _name in entries], lambda number: self.window.act(lambda: self.flight.look_at(entries[number][1])))

    # Go to the canvas on which something lies, and show it there.
    def visit(self, name: str) -> None:
        session, is_edge = self.window.session, name in self.flight.whole.edges
        self.end()
        # In rows or in a graph it might not be shown.
        session.set_perspective("canvas")
        session.show_finding({"things": [] if is_edge else [name], "relations": [name] if is_edge else [], "words": ""}, *self.window.canvas_size(), of=session.places_of)

    # ---- mouse and keys ----

    # A button went down on the picture.
    def press(self, button: int) -> None:
        self.flight.press(*self.window._at(), slide=button == dpg.mvMouseButton_Middle)

    # A button went up anywhere.
    def release(self) -> None:
        self.flight.release(*self.window._at())

    # The pointer moved.
    def move(self) -> None:
        if self.flight.move(*self.window._at()):
            self.window.needs_drawing = True

    # Pressed twice: go there.
    def double_click(self) -> None:
        name = self.flight.at(*self.window._at())
        if name is not None:
            self.visit(name)

    # A key was pressed. Those that fly are looked at in every frame.
    def key(self, key: int, control: bool) -> None:
        if control and key == dpg.mvKey_F:
            self.find()
        elif control:
            return
        elif key == dpg.mvKey_Escape and self.flight.chosen is not None:
            self.flight.chosen = None
        elif key in (dpg.mvKey_Escape, dpg.mvKey_3, dpg.mvKey_C):
            self.end()
        elif key == dpg.mvKey_Home:
            self.see_all()
        elif key == dpg.mvKey_F5:
            self.ask()
        elif key in (dpg.mvKey_Return, dpg.mvKey_NumPadEnter) and self.flight.chosen is not None:
            self.visit(self.flight.chosen)

    # Do what belongs to one frame: take the answer, and fly on.
    def frame(self) -> None:
        now = time.monotonic()
        passed, self._when = now - self._when, now
        answer = self.window.session.take_places()
        if answer is not None:
            self.flight.show(*answer)
            if self._fresh:
                self.see_all()
                self._fresh = False
            self.window.needs_drawing = True
        control = dpg.is_key_down(dpg.mvKey_LControl) or dpg.is_key_down(dpg.mvKey_RControl)
        ways = {way for key, way in _WAYS.items() if dpg.is_key_down(key)} if not self.window.dialogs.open and not control else set()
        if ways:
            self.flight.fly(ways, passed)
        if ways or self.flight.tick(passed):
            self.window.needs_drawing = True
