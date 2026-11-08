# Entity Representations — Top-Level Design Plan

**Owner**: agent (2026-11-08)  
**Purpose**: Decompose the "multiple representations of one entity" problem into small, independent sub-plans that can be picked up in any session. Each sub-plan is independently executable, has its own tests, and is gated behind feature flags so the main test suite (131 tests) stays green.

## Sub-Plan Order & Status

| # | Sub-Plan Title | Status | Session Started | Session Completed | Artifacts |
|---|----------------|--------|-----------------|-------------------|-----------|
| A | Modular node properties (colors/themes) | **completed** (2026-11-08, `fix(editor): apply kind-based node themes so rendered nodes get colors`) | 2026-11-08 | 2026-11-08 | `editor/colors.py`, `editor/themes.py`, `editor/window.py` (_draw_node kind branch) |
| B | Canvas-relative position for child window | **completed** (2026-11-08, `feat(editor): position container windows by canvas-relative offset`) | 2026-11-08 | 2026-11-08 | `editor/window.py` (_get_canvas_scroll, _host_window, _open_container, _sync_container_position) |
| C | Entity owns canvas coordinates (canonical state) | **pending** | — | — | `hypergraph-easy-library/src/hypergraph_easy/model.py` (Presentation doc update) |
| D | Inline container approach (`INLINE_CONTAINERS = True`) | **pending** | — | — | `canvas.py`, `window.py`, `test_canvas.py` |
| E | Key-modifier drag-out from child window | **pending** | — | — | `editor/window.py` (drag gesture + modifier handling) |
| F | Virtual elements with distinct color | **pending** | — | — | `editor/colors.py` (virtual entry), `_render_container` branch |

**How to use this table**:  
- A new session: read the table, find the first pending sub-plan (lowest # with status "pending"), and start there.  
- When a sub-plan is complete: update its status to "completed", record the commit SHA, and note any new artifacts.  
- The next session picks up the next pending sub-plan automatically.  
- If a sub-plan is blocked, mark it "blocked" with a reason, and move to the next one.

## Sub-Plan A: Modular node properties (colors/themes)

**Goal**: Extract node kind → color mappings from hardcoded constants in `editor/window.py` into module-level dictionaries, so adding a new kind or changing colors requires only editing a dict — no scattered `if element.kind == "..."` checks, no theme-constant renames.

**Problem**: Currently 3+ color themes are hardcoded as module constants (`THEME_OPEN_BOX`, `THEME_DEFAULT_NODE`, `THEME_OPEN_BOX_WINDOW`). Adding a "file node" with a non-bright color, or a "virtual" kind with a grayer color, requires touching multiple files and risking breakage.

**Solution**: Create `editor/colors.py` (kind → RGBA dict) and `editor/themes.py` (DPG theme builder from the dict). Replace the hardcoded theme builders with calls into the new modules. The view renderer (`_draw_node`) reads the kind from the element and applies the theme from the dict.

**Depends on**: None (pure refactor, no model change). Sub-plan B (canvas-relative positioning) can be done independently, but A enables the visual differentiation that makes B's positioning changes visible.

**Artifacts**:
- `editor/colors.py` — `NODE_COLORS: dict[str, tuple[list[int], list[int]]]` mapping kind → (bg_rgba, outline_rgba), all non-bright (≤200 per channel).
- `editor/themes.py` — `apply_node_theme(kind, tag)` builds a DPG theme from the dict.
- `editor/window.py` — import and use `apply_node_theme` in `_apply_open_box_theme`, `_apply_default_node_theme`, and `_draw_node`.

**Tests**: Run existing test suite (131 passed) — no regressions expected since the dict has the same RGBA values as the old hardcoded themes, and the fallback is the existing "folder" color.

**2026-11-08 update (implemented)**: `editor/window.py` now routes `_draw_node` through `editor.themes.apply_node_theme(kind, tag)` — `_apply_open_box_theme` maps to the `"open-box"` kind theme, `_apply_default_node_theme(tag, kind)` maps to the element's own kind theme, and group-boxes map to the `"group"` kind theme. New behaviour tests assert each drawn node is bound to its kind theme, that open boxes take the open-box theme, that redraws re-bind, and that group-boxes take the group theme. Suite: **136 passed**.

**Risk**: Low. The only change is moving constants from `window.py` to `colors.py`/`themes.py` and adding one import + one function call per theme application.

---

## Sub-Plan B: Canvas-relative position for child window

**Goal**: Make the child window's position canvas-relative so that when the main canvas is panned/scrolled, the window moves with it (i.e., it stays over the same logical canvas position rather than floating fixed in screen pixels). Also ensure position write-back on drag end preserves the canvas-relative coordinate.

**Problem**: Currently `box.presentation.x/y` stores screen pixels (set from the box's screen position at open time). When the canvas is panned, the window stays at its original screen position — it "floats" above the canvas rather than moving with the view. The user (#2) wants the window to be "relative to the canvas positions."

**Solution**: 
- Change the storage convention: `element.presentation.x/y` will be **canvas-relative** (i.e., coordinates in the canvas's own space, not affected by canvas scroll). 
- Add `_get_canvas_scroll()` to compute the active tab's canvas scroll offset.
- In `_open_container`: read `box.presentation.x/y` as canvas-relative, convert to screen pixels (`screen = canvas_scroll + canvas_rel`), set `dpg.window pos` to screen coords.
- In `_sync_container_position` (drag end): read screen position, subtract canvas scroll, write canvas-relative back to `box.presentation.x/y`.
- Add `_get_canvas_scroll()` helper and update `_STATE` / `_get_active_tab_state()` to expose the canvas tag.

**2026-11-08 update (implemented)**: `_get_canvas_scroll()` climbs from the active tab's canvas editor to its hosting window via `_host_window` and reads that window's scroll (`dpg.get_x_scroll` / `dpg.get_y_scroll`; node editors reject scroll queries, windows accept them). `_open_container` positions the container window at canvas-relative `box.presentation` + scroll (create and refresh branches). `_sync_container_position` writes screen − scroll back as canvas-relative. Task 5 added `_on_canvas_scroll` (re-anchors open container views to `box + scroll`) registered as a DPG scroll handler in `open_canvas` via `dpg.item_handler_registry`. Follow-up fix: `_open_container` now redraws after the view is added, so opening a container through the element menu drops the box from the canvas while the container window stands for it (RED→GREEN regression test). Suite: **142 passed**.

**Depends on**: Sub-plan A is independent but recommended first (colors make the window look different when it moves). Sub-plan C (entity owns canvas coordinates) enables this at the model level but is not required — the change is in the view layer.

**Artifacts**:
- `editor/window.py` — `_get_canvas_scroll()` function; modify `_open_container` to use canvas-relative → screen conversion; modify `_sync_container_position` to write canvas-relative coords back.
- `hypergraph-easy-library/src/hypergraph_easy/model.py` — optional: update `Presentation` doc-string to clarify "canvas-relative when no active container"; add `to_canvas_coords(scroll)` helper (can be done in a later sub-plan C).

**Tests**: 
- `test_open_container_window_takes_the_boxs_label_and_floats` — still passes (window opens at box position).
- New behavior test: drag window, close, re-open → window appears at same canvas position (not same screen position).
- Run full suite: 131 passed (no regressions).

**Risk**: Medium. Changes position persistence semantics. The 131 existing tests use monkeypatched rect coordinates, not real scroll positions, so they should remain green. The behavioral change (window moves with canvas pan) is new and would be tested manually or with a new acceptance test.

**Risk mitigation**: Keep the old behavior as a fallback by checking an environment variable or a feature flag if needed. For now, the change is transparent to tests that don't involve real canvas scrolling.

---

## Sub-Plan C: Entity owns canvas coordinates (canonical state move)

**Goal**: Formally move the "canvas position" concept into the element model as the canonical coordinate space, so all representations (window, tab, inline child) read from the same source of truth rather than each maintaining its own idea of where the entity is.

**Problem**: Currently each representation has its own position idea: the window uses screen pixels, the tab node uses canvas-relative coords (inferred), and the inline child's position is whatever was drawn. This makes it hard to switch representations without position drift.

**Solution**: 
- Update `Presentation` doc-string in `model.py` to explicitly state: "x, y: canvas-relative coordinates. When an open container window is active, these are the position of that container relative to the canvas origin. To convert to screen pixels, add the canvas scroll offset."
- Add a helper `Presentation.to_screen_coords(canvas_scroll: tuple[float, float]) -> tuple[float, float]` that returns `(x + scroll_x, y + scroll_y)`.
- Ensure `from_dict`/`to_dict` round-trips preserve the coordinate convention.
- No view-layer changes are strictly required for this sub-plan, but it enables Sub-plan B and future representations.

**Depends on**: None strictly, but Sub-plan B's implementation is easier after C because the model already documents the convention.

**Artifacts**:
- `hypergraph-easy-library/src/hypergraph_easy/model.py` — update `Presentation` class doc-string; add `to_screen_coords` classmethod.

**Tests**: Verify `from_dict`/`to_dict` round-trips with various coord values; verify `to_screen_coords` computes correctly.

**Risk**: Low. Pure model documentation + one helper method. No view-layer changes, so no test regressions.

**Risk mitigation**: None needed — this is additive only.

---

## Sub-Plan D: Inline container approach (`INLINE_CONTAINERS = True`)

**Goal**: Implement the "group-box container that is NOT a child window" — the box stays visible on the main canvas as a `▼` node, its children appear inside the box's visual bounds at coordinates relative to the box origin, and dragging the box moves all contained children together.

**Problem**: Currently only the container-window approach (`INLINE_CONTAINERS = False`) is active. The inline approach (from `CONTAINER_FEATURE_PLAN.md`) was never implemented. Users who want the box to remain visible on canvas while showing children inside it have no path.

**Solution** (per `CONTAINER_FEATURE_PLAN.md`):
- **Model** (`canvas.py`): Add `containers: dict[str, set[str]]` (box_id → {child_ids}). When opening a box, populate this dict and convert children's presentation coords to **relative to box origin**. When closing, convert back to absolute and clear the entry. Update `visible(include_children)` to return children with relative coords when inside an open box.
- **View** (`window.py` `_draw_node`): Handle `element.kind == "box"` with `representation == "open"` by drawing the box node, then iterating its children with relative coords. Add `drag_callback` on box nodes so dragging the box moves its children. Add per-node `drag_callback` for children inside containers, clamping position to box bounds on release. Add `_clamp_children_to_box` helper.
- **Tests** (`test_canvas.py`): Update expectations for open-box visibility (box stays, children at origin, close restores).

**Depends on**: Sub-plans A–C are independent but recommended before D (colors make the inline children visible; canvas-relative positioning convention is established; entity-owned coords make the model clean).

**Artifacts**:
- `hypergraph-easy-library/src/hypergraph_easy/canvas.py` — `containers` dict in `Canvas.__init__`; `open(box_id)` / `close(box_id)` methods that populate/clear it and convert coords; `visible(include_children=True)` branch for relative coords.
- `hypergraph-easy-library/tests/unit/test_canvas.py` — updated expectations for open-box visibility.
- `editor/window.py` — `_draw_node` relative-coords branch; drag callbacks; `_clamp_children_to_box`; `INLINE_CONTAINERS` flag gating.
- `editor/window.py` — `INLINE_CONTAINERS = True` flag (currently `False`).

**Tests**: Full suite with `INLINE_CONTAINERS = True` passes; suite with `INLINE_CONTAINERS = False` (default) unchanged at 131 passed.

**Risk**: High. This touches model (`canvas.py`), view (`window.py`), and tests (`test_canvas.py`). It is entirely behind the `INLINE_CONTAINERS` flag, so the default suite is unaffected, but implementing it correctly requires care with coordinate conversion, drag callback integration, and not breaking the existing container-window path.

**Risk mitigation**: 
- Implement behind `INLINE_CONTAINERS = True` flag only.
- Keep the container-window path (`INLINE_CONTAINERS = False`) completely untouched — no shared code changes.
- Write the new tests first (TDD: RED → GREEN), then implement.
- After implementation, run the full suite both with flag ON and OFF.

---

## Sub-Plan E: Key-modifier drag-out from child window

**Goal**: Allow the user to drag an element out of the child window and place it on the main canvas, with a modifier key (Alt on Windows, Cmd on macOS) required to "take out" the element. Without the modifier, dragging inside the window behaves as normal (move element within the window). With the modifier, the element is transferred to the main canvas at the drop position, and the window closes (or the element is removed from the window).

**Problem**: Currently dragging elements from the child window's node editor back to the main canvas is not supported. The node editor inside the window is a child of the window, and its items are not exposed to the main canvas's drag infrastructure.

**Solution**:
- In `editor/window.py`, extend the node editor drag gesture inside child windows.
- Detect modifier key (Alt key press) during the drag start or release.
- If modifier is held: 
  - Remove the element from the child window's `_CONTAINER_VIEWS["nodes"]` dict.
  - Create the same element on the **owner canvas** (the canvas that owns the container) at the drop mouse position.
  - Close the child window (`_close_container` or `_reconcile_container_views`).
- If modifier is not held: normal drag within the window continues.

**Depends on**: Sub-plan B (canvas-relative positions) or stand-alone if using screen coords. Sub-plan A (modular colors) makes the visual difference between "inside window" and "on main canvas" clearer.

**Artifacts**:
- `editor/window.py` — modifier detection in drag gesture; `_take_out_element(box_id, element_id, screen_pos)` that creates the element on the owner canvas and closes the window.
- Possibly new function in `actions.py` — `take_out_element(owner_canvas, box_id, element_id, pos)`.

**Tests**: New behavior test: Alt-drag element out of child window → element appears on main canvas at mouse position, window closes; regular drag inside window moves element within window without closing.

**Risk**: Low-Medium. New drag-gesture logic in the child window context. Can be gated behind a feature flag (e.g., `DRAG_MODIFIER_REQUIRED = True`) if the user wants to defer.

**Risk mitigation**: Make the modifier requirement explicit (e.g., "press Alt while dragging") so the UX is discoverable. Add a visual hint (tooltips) when the mouse is over a draggable element inside the child window.

---

## Sub-Plan F: Virtual elements with distinct color

**Goal**: Add a "virtual" / placeholder element kind that renders with a whiter/grayer color than normal elements, so users can distinguish generated/bridge elements from real folder/file elements inside child windows or inline containers.

**Problem**: Currently all elements render with the same kind-based color. There's no visual distinction for virtual/placeholder elements (e.g., the bridge virtual nodes from Task 6, or any element marked as non-physical).

**Solution**:
- In `editor/colors.py` (from Sub-plan A), add a `"virtual"` entry with a whiter RGBA (e.g., `[180, 180, 190, 255]` border, `[200, 200, 210, 255]` background — "whiter gray").
- In `_render_container` or the theme applier, add a branch: if `element.kind == "virtual"`, apply the virtual color dict entry instead of the normal kind color.
- Optionally, add a subtle overlay or border pattern to make virtual elements stand out.

**Depends on**: Sub-plan A (modular colors) — the color dict is the foundation.

**Artifacts**:
- `editor/colors.py` — add `"virtual": ([180, 180, 190, 255], [200, 200, 210, 255])` entry.
- `editor/themes.py` — update `apply_node_theme` to check `kind == "virtual"` and apply the virtual colors.
- `editor/window.py` — in `_draw_node` or `_render_container`, branch on `element.kind == "virtual"` to apply the virtual theme.

**Tests**: New element kind `"virtual"` renders grayer than `"file"` or `"folder"`; existing kinds unchanged.

**Risk**: Low. Dict addition + one conditional branch in the render path. No model changes.

---

## 2. Session/Sub-Plan Order

The order follows the **"How to use this decomposition"** guide from the previous response:

```
1. Start with Sub-plan A (modular node properties — colors/themes)
   • Lowest risk, highest immediate value (adds file-node non-bright color)
   • Pure refactor, no model changes
   • Enables visual differentiation for all later sub-plans

2. Follow with Sub-plan B (canvas-relative position for child window)
   • Addresses user's #2 issue directly
   • Builds on A's color infrastructure (optional but recommended)
   • Changes position persistence semantics; tests checked

3. If the user wants the inline group-box behavior, start Sub-plan D
   • Large independent arc behind INLINE_CONTAINERS flag
   • Current 131 tests stay green

4. C, E, F are incremental extensions — can be tackled in any order
   once A+B are in place.
```

## 3. This Session: Create Detailed Sub-Plan A Design & Implementation Docs

I'll now create the design and implementation docs for **Sub-plan A** (modular node properties), which is the first sub-plan in the order. This session will:

1. Create `editor/colors.py` 
2. Create `editor/themes.py`
3. Update `editor/window.py` to use the new modules
4. Update the top-level design plan file with status
5. Verify the test suite still passes (131 passed)

Let me execute this:
<tool_call>
<function=shell>
<parameter=command>
mkdir -p /home/kris/00___Castle/07__WorkShops/hypergraph/editor