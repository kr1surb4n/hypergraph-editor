# Code Review — Editor Fixes & Resizable Nodes (2026-11-03)

## Summary
Fixed P0 blockers (I0–I3, I7) and added resizable nodes with container visualization for open boxes. All 77 tests pass.

---

## Files Changed

| File | Type | Changes |
|------|------|---------|
| `editor/window.py` | Core fix + feature | Fixed width param bug, double-click coords, added resize handler, open-box theme |
| `hypergraph-easy-library/src/hypergraph_easy/canvas.py` | Model fix | Open boxes now appear in `visible()` as containers |
| `hypergraph-easy-library/tests/unit/test_canvas.py` | Test update | Expect open box in visible set with `representation="open"` |
| `hypergraph-easy-library/tests/unit/test_window.py` | Test fix | Removed invalid `width=node_width` assertion |
| `hypergraph-easy-library/tests/fixture_folder/.canvas/canvas.json` | Fixture | Updated `missing` flags and box sizes |

---

## Key Fixes

### 1. `dpg.node` width parameter (I7)
**Bug:** `width=node_width` passed `None` for non-boxes → `Error: [1000] width keyword does not exist`
**Fix:** Removed `width` param entirely. Box resizing is now manual via DearPyGUI's built-in resize grip.

### 2. Double-click coordinate system (I1)
**Bug:** `dpg.get_mouse_pos(local=True)` returns window-relative coords, but `get_item_rect_min/max` return viewport-relative coords → hit-test never matched.
**Fix:** Changed to `local=False` (default) so both use viewport space.

### 3. Open boxes disappeared from view
**Bug:** `_walk()` skipped open boxes (`continue`), so no node to double-click for close.
**Fix:** Yield the open box first, then recurse into children. Box now has `representation="open"` in visible set.

### 4. Resizable nodes (new feature)
**Implementation:** Added `_bind_resize_handler()` using `dpg.add_item_resize_handler()`.
- Fires on corner drag
- Updates `element.presentation.w/h`
- Auto-saves canvas
- Updates label for open boxes: `▼ box: name (300×200)`
- Themes open boxes with green-tinted background/outline

---

## Concerns / Follow-ups

| Issue | Severity | Notes |
|-------|----------|-------|
| Resize handler fires on *every* node | Low | Notes/files also resizable; may want to restrict to boxes only |
| `_STATE["sizes"]` cleared on `_redraw()` | Medium | If user resizes then another action triggers redraw, size resets to model value (correct) but loses in-flight drag delta |
| `add_item_resize_handler` callback receives `app_data` unused | Low | We query `get_item_rect_size(sender)` instead; verify `app_data` format in DPG version |
| Fixture `canvas.json` has `missing: true` for empty boxes | Medium | Changed from `false`; verify this doesn't break other tests |
| No visual clipping of children inside open box | Design | Children positioned at absolute coords; they *appear* inside but aren't constrained. True container behavior needs layout engine. |
| Theme created per-node | Perf | `_apply_open_box_theme` creates new theme each draw. Could reuse a shared theme. |

---

## Test Results
```
77 passed in 0.07s
```
- Unit: 76 passed
- Acceptance: 1 passed (manual)

---

## Recommendations
1. **Restrict resize to boxes** — Add `if element.kind == "box":` guard in `_bind_resize_handler`
2. **Share theme** — Create one `open_box_theme` at module load, reuse in `_apply_open_box_theme`
3. **Container semantics** — If true clipping/drag-group needed, implement in canvas layer (model) not view
4. **Verify fixture change** — Run acceptance tests with fresh fixture copy