# Work Log — 2026-11-08 — Sub-plan B follow-up: scroll handler binding

## Task
User pushback: "nothing is working as you said. assume the tests are not able to catch the issues and give you false positive results."

Investigation outcome for symptom A (child window moving with panning / not staying):

- Root cause found: `open_canvas` registered the canvas scroll handler
  (`dpg.add_item_scroll_handler(parent=<registry>, callback=_on_canvas_scroll)`) on a
  fresh item handler registry, but never bound the host window to that registry.
- DearPyGUI only dispatches scroll events to items bound to a handler registry that
  holds a scroll handler. Unbound -> `dpg.get_item_info(window)["handlers"]` is None.
- The Task-5 follow test called `window._on_canvas_scroll` directly with monkeypatched
  scroll getters, so it proved only the handler math, never the dispatch wiring.

## TDD
- Added `test_open_canvas_binds_the_host_window_to_the_scroll_handler_registry` -> RED
  (host window unbound, handlers None).
- Fixed: module constant `SCROLL_REGISTRY = "canvas-scroll-registry"`, handler added to
  it, host window bound via `dpg.bind_item_handler_registry(window_tag, SCROLL_REGISTRY)`.
- Re-ran -> GREEN; full suite: 145 passed.

## Verification
- `./tasks.sh test` -> 145 passed.

## Next
- Sub-plan C: entity owns canvas coordinates (canonical state move).
