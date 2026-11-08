# Work Log — 2026-11-08 — Sub-plan B follow-up: menu-open redraw + scroll follow

## Task
Sub-plan B follow-up on the user's reported issues:
1. Child window moving while panning — addressed by Task 5 (`_on_canvas_scroll` + registration; window now re-anchors on scroll; regression-tested).
2. Box still present when the representation changes to a child window — root-caused: `_open_container` added the container view but did not redraw, so the owner canvas kept rendering the box; fixed by `_redraw()` after opening.

## TDD
- Issue 2: RED `test_open_container_via_menu_drops_the_box_from_the_canvas` (box still drawn → True) → GREEN after `_redraw()` in `_open_container`.
- Issue 1: Task 5 regression `test_open_container_window_follows_a_canvas_scroll` (GREEN).

## Verification
- `./tasks.sh test` → **142 passed**.

## Next
- Sub-plan C: entity owns canvas coordinates (canonical state move).
