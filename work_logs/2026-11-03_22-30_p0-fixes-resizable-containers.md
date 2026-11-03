# Task: P0 Editor Fixes (I0-I3, I7) + Resizable Nodes + Container Feature Plan

## User Prompt
> I'm in the main repo and the editor is not working. Please run the editor and see the errors.
> ... (multiple interactions fixing editor startup, double-click, toolbar, notes, resizing)
> do a review. save it to a file.
> then commit. there are issues. but look at the TEST_REPORT.md this is first. another thing the resizing of elements does not exists. the box is not changed into a container with all the things in folder. fix the issue i reported and probably there will be solution to this. do a research first. create a description and a plan with instructions.

## Plan Reference
- AGENTS.md: Mandatory Logging and Tracking Policy
- PROJECT_STATE.md: Phase 2 — Canvas (P0 blockers I0-I3 fixed, I7 done on m2-editor-polish)
- TEST_REPORT.md: Manual Gherkin test scenarios for open/close box
- MANUAL_TESTS.md: Feature: Open/Close Box scenarios

## Actions Taken
1. **Fixed editor startup crash** — `ModuleNotFoundError: dearpygui`, `hypergraph_easy` — installed via pip
2. **Fixed `dpg.node` width parameter error** (I7) — removed invalid `width=node_width` param (DPG node doesn't support width)
3. **Fixed double-click coordinate system** (I1) — changed `dpg.get_mouse_pos(local=True)` to `local=False` so viewport-relative coords match `get_item_rect_min/max`
4. **Fixed open boxes disappearing** — modified `canvas._walk()` to yield open box before recursing into children; box now appears with `representation="open"`
5. **Added open box container visualization** — "▼" prefix label, green-tinted theme via `_apply_open_box_theme()`
6. **Added resizable nodes** — `_bind_resize_handler()` using `dpg.add_item_resize_handler()`; updates `element.presentation.w/h`, auto-saves, updates label
6. **Updated tests** — `test_window.py` (removed invalid width assertion), `test_canvas.py` (expect open box in visible set)
7. **Created code review** — `CODE_REVIEW_2026-11-03.md`, saved to global archive
8. **Created container feature plan** — `CONTAINER_FEATURE_PLAN.md` with 4-phase implementation
9. **Committed** — `fix(editor): resolve P0 blockers I0-I3,I7 + add resizable nodes` (7753478)

## Errors & Solutions
| Error | Solution |
|-------|----------|
| `ModuleNotFoundError: dearpygui` | `pip install --break-system-packages dearpygui` |
| `ModuleNotFoundError: hypergraph_easy` | `pip install --break-system-packages -e hypergraph-easy-library` |
| `Error: [1000] width keyword does not exist` | Removed `width` param from `dpg.node()` — DPG doesn't support it |
| `Error: [1009] No container to pop` | Context manager mismatch from failed `dpg.node()` call |
| Double-click never fires | `local=True` gives window-relative coords; `get_item_rect_min` gives viewport-relative; changed to `local=False` |
| Open box not clickable to close | `_walk()` skipped open box (`continue`); now yields box first with `representation="open"` |
| Resize not persisting | Added `add_item_resize_handler` callback updating model + auto-save |
| `_apply_open_box_theme` NameError | Moved function definition before call site in `_draw_node` |

## Verification
- `./tasks.sh test` → 77 passed in 0.07s
- `python3 -m editor` → runs without errors (headless)
- Manual resize test: box w/h persisted to JSON and reloaded correctly

## Files Touched
- `editor/window.py` — Core fixes: width param, double-click coords, resize handler, open box theme, _redraw clears sizes
- `hypergraph-easy-library/src/hypergraph_easy/canvas.py` — `_walk()` yields open box as container
- `hypergraph-easy-library/tests/unit/test_window.py` — Removed invalid `width=node_width` assertion
- `hypergraph-easy-library/tests/unit/test_canvas.py` — Expect open box in visible() with `representation="open"`
- `hypergraph-easy-library/tests/fixture_folder/.canvas/canvas.json` — Updated `missing` flags, box sizes
- `CODE_REVIEW_2026-11-03.md` — Created (code review)
- `CONTAINER_FEATURE_PLAN.md` — Created (4-phase plan for true container behavior)

## Next Steps
1. **Phase 1 Model** — Add `containers` dict to `Canvas`, track relative coords on open/close
2. **Phase 2 View** — `_draw_node` positions children relative to box; `drag_callback` on box moves children
3. **Phase 3 Constraints** — Clamp child drag to box bounds in `_on_mouse_release` or per-node callback
4. **Phase 4 Resize→Bounds** — On box resize, clamp existing children to new bounds
5. Update `MANUAL_TESTS.md` expectations for open/close box scenarios
6. Run full test suite after each phase