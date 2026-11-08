# Work Log — 2026-11-08 — Sub-plan B follow-up: mouse wheel pan dispatch

## Task
User pushback: "there are still the same issues. analyze the code step by step and tell me how it works. do not fix anything. check documentation of dearpygui" -> then "yes do. investigate the problem".

## Investigation
- Re-traced the pan chain: registration (scroll handler + bind), open/close/drag bookkeeping.
- DearPyGui docs: global handlers include Mouse -> Wheel (dpg.add_mouse_wheel_handler);
  item handler events list does not include Scroll (dpg.add_item_scroll_handler exists).

## Hypothesis
Mouse-wheel pans are delivered via the global mouse wheel handler, not the item scroll
handler; the bound item scroll handler may only cover scrollbar drags.

## TDD
- New test: test_canvas_pan_via_mouse_wheel_reanchors_open_container_windows -> RED
  (module had no _on_mouse_wheel).
- Fix: _on_mouse_wheel delegates to _on_canvas_scroll; registered via
  dpg.add_mouse_wheel_handler in the global handler registry in open_canvas.

## Verification
- Targeted tests: 6 passed. ./tasks.sh test -> 146 passed.

## Next
- Sub-plan C: entity owns canvas coordinates (canonical state move).
