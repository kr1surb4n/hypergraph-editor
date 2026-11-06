# Tab-first implementation (building blocks for inline containers)

## Objective
Implement the tab-first editor architecture so that:
1. Each folder box opens in its own tab showing that box's **child canvas** (not the parent canvas).
2. The tab renderer (`_render_canvas`) and `Canvas.visible(include_children=...)` are reusable building blocks for the future inline-container version.
3. All P0/P1 tab lifecycle bugs are fixed: duplicate-tab crash, stale state on close, reopen-after-close.

## Changes

### `hypergraph-easy-library/src/hypergraph_easy/canvas.py`
- Added public `Canvas.child_canvas(box_id)` — returns the child canvas for a folder box (loads if needed).
- Added `include_children: bool = True` to `Canvas.visible()` and `_walk()`:
  - `True` (default): open boxes expand inline (existing container view, unchanged).
  - `False`: open boxes stay single nodes — the **tab view**. This is the seam the inline version will flip later.

### `editor/window.py`
- **Tab state schema** now includes:
  - `box_id` — the box this tab represents (None for root)
  - `owner_canvas` — the canvas that holds the box (for closing it on tab close)
  - `parent_tab` — the tab that opened this one (for returning on close)
- **`_reconcile_tabs()`**: uses `owner_canvas` + `box_id` to close the box when its tab disappears. Falls back to `parent_tab` then `root` when the active tab was closed.
- **`_close_tab(tab_tag)`**: helper that selects the parent tab, deletes the DPG tab, runs reconcile, and redraws. Replaces dead `_close_box_tab`/`_dispatch_tab_event`.
- **`_open_box_tab(box_id)`** rewritten:
  - If the tab already exists → switch to it (fixes P0 duplicate-tab crash).
  - Else find the box on the active tab's canvas, get its **child canvas** via `owner_canvas.child_canvas(box_id)`, create a tab showing that child canvas, store `owner_canvas`/`box_id`/`parent_tab`, select the new tab.
  - Returns early for free/group boxes (no child canvas).
- **`_render_canvas(canvas, parent, tab_state, offset)`** extracted — the shared drawing path for tabs (offset 0) and later inline containers (offset = box absolute position).
- **`_redraw()`** calls `_render_canvas(active_canvas, include_children=False)` → open boxes stay single nodes in every tab.
- **`_draw_node(offset)`** accepts an offset; free boxes show their name ("group") instead of `free:<uuid>`.
- **`_handle_global_double_click`**: folder boxes open/close their tab; free/group boxes toggle representation inline.
- **`_on_add_box`** simplified: creates a hand-made box on the active tab's canvas, no child-canvas offset math, no tab open.
- **`open_canvas()`**: clears `_STATE` at startup; root tab state includes new fields; removes dead `_STATE["editor"]`.
- Added `INLINE_CONTAINERS = False` seam; `_on_node_resize` and `_on_mouse_release` skip container clamping until inline mode is enabled.

### Tests added / updated
- `test_visible_can_keep_open_boxes_as_single_nodes` — `visible(include_children=False)` keeps open boxes as nodes.
- `test_child_canvas_returns_the_folder_canvas` — public `child_canvas()` loads the folder's canvas; free boxes return None.
- `test_open_box_tab_attaches_tab_and_switches` updated: verifies tab shows child canvas (`inner.txt` drawn), root shows box as node only.
- `test_closing_tab_cleans_state_and_closes_box` updated: uses owner_canvas/box_id from tab state.
- `test_reopening_existing_box_tab_switches_without_duplicate` — regression test for P0 duplicate-tab crash.
- `test_close_tab_helper_returns_to_root_and_closes_box` — regression test for `_close_tab` lifecycle.
- `test_render_canvas_applies_inline_offset` — building-block test proving `_render_canvas` places a canvas at an extra offset (the inline container will use this).

### Mutation verification
- Disabled the existing-tab check in `_open_box_tab` → test `test_reopening_existing_box_tab_switches_without_duplicate` fails with the original P0 error (`[1009] No container to pop`).
- Made `_close_tab` early-return → test `test_close_tab_helper_returns_to_root_and_closes_box` fails (tab stays in state, box stays open).
- Both regressions confirmed.

## Deferred (next brainstorm)
- Inline-container version: render a child canvas inside its parent box node using `_render_canvas(canvas, container_parent, state, offset=box_pos)` and flip `include_children=True` for that view.
- `INLINE_CONTAINERS = True` to re-enable container clamping on resize/drag.
- Group/hand-made boxes: show their members inline (currently just a node).
- Persistent tab state across restarts (currently only root restores).
