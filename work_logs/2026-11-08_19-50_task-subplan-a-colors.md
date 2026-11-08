# Work Log — 2026-11-08 — Sub-plan A: make node colors actually applied

## Task
Sub-plan A of `2026-11-08-entity-representations.md` (modular node properties / colors / themes) was written and marked complete, but the renderer was never rewired: `editor/window.py` kept its own hardcoded `_apply_open_box_theme` / `_apply_default_node_theme`, and `_draw_node` branched only on `is_open_box`, so regular nodes went to a shared default theme that paints no background at all. User report: "colors are not applied to nodes".

## Investigation
- Read design doc sub-plan A, `editor/colors.py`, `editor/themes.py`, `editor/window.py`, existing tests, `tasks.sh`.
- Confirmed DPG 2.3.1 theme API: `dpg.theme`, `dpg.theme_component`, `dpg.add_theme_color/style`, `dpg.bind_item_theme`, `dpg.does_item_exist`, `dpg.get_item_info(item)["theme"]` (bound theme tag readable in headless contexts).
- Root cause confirmed: `_draw_node` sent every non-open-box element to `_apply_default_node_theme`, which bound to the shared `theme-default-node` (background none) — no kind ever got its color; open boxes got a hardcoded green via `theme-open-box`.

## TDD
- Phase 1 (investigation): why colors are not applied → renderer never called the new theme modules.
- Phase 2 (new tests, RED): added 5 behaviour tests to `hypergraph-easy-library/tests/unit/test_window.py`:
  - `test_drawn_note_node_binds_the_note_kind_theme` — drawn note → bound to `theme-node-note`.
  - `test_drawn_file_node_binds_the_file_kind_theme` — drawn file → bound to `theme-node-file`.
  - `test_open_box_node_binds_the_open_box_kind_theme` — open box → bound to `theme-node-open-box`.
  - `test_group_box_node_binds_the_group_kind_theme` — closed group-box → bound to `theme-node-group`.
  - `test_redraw_keeps_the_drawn_node_kind_theme` — redraw re-binds to the kind theme.
- All 5 failed pre-fix (`theme-default-node` / `theme-open-box` observed) — RED confirmed.
- Phase 3 (implement, GREEN): rewired `editor/window.py` through `editor.themes.apply_node_theme`; `editor/themes.py` now builds one theme per kind (`theme-node-<kind>`, fallback folder) and binds the node to it. Full suite: **136 passed**.

## Verification
- `./tasks.sh test` → **136 passed** (was 131; +5 new).
- Behaviour compared with design `2026-11-08-entity-representations.md` sub-plan A: colors.py `NODE_COLORS`, hover/selected boosts, padding 6, corner 4, dot hidden, fallback folder — all present and now actually applied.

## State
- Design sub-plan A marked completed (2026-11-08) with commit to follow.
- Sub-plans B–F remain pending; colors/themes infrastructure is now in place for them.

## Next
- Sub-plan B (canvas-relative child window position) next.
