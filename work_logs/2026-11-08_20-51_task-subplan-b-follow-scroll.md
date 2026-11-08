# Work Log — 2026-11-08 — Sub-plan B Task 5: container window follows canvas scroll

## Task
User report: child windows were supposed to be anchored to the main canvas and stay there as the view pans — but after Sub-plan B positioning, no live follow existed.

## TDD
- Task 5 (RED→GREEN): `_on_canvas_scroll(sender, app_data)` re-anchors every open container view to `box.presentation + scroll`; registered in `open_canvas` via `dpg.item_handler_registry` + `dpg.add_item_scroll_handler(parent=scroll_registry, callback=_on_canvas_scroll)` (scroll handlers need an ItemHandlerRegistry parent; Stage/TemplateRegistry/ItemHandlerRegistry are acceptable).
- Test: `test_open_container_window_follows_a_canvas_scroll` — open container at box (100,200)+scroll(30,50) → window (130,250); move scroll → call handler → window moves to (230,450).

## Verification
- `./tasks.sh test` → **141 passed**.

## Next
- Sub-plan C: entity owns canvas coordinates (canonical state move).
