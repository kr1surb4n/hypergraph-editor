# Container Window Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the container view into a floating window that IS the box: movable, resizable, closable, labeled, remembers its position, closes back into a box node.

**Architecture:** `_open_container` swaps `dpg.child_window` for a floating `dpg.window`; `_render_canvas` skips boxes whose container window is open (view state, model untouched); position write-back and X-close reconciliation keep the box element and the window in sync.

**Tech Stack:** Python 3.13, DearPyGUI 2.3.1, pytest.

**Spec:** `docs/superpowers/specs/2026-11-08-container-window-design.md`

## Global Constraints

- Gate before every commit: `./tasks.sh test` (currently **124 passed**).
- DearPyGUI 2.3.1 cannot render without a viewport: never render in tests; rect-based behaviour uses the fake-layout seam (monkeypatch `get_mouse_pos`/`get_item_rect_min`/`get_item_rect_size`).
- Comments: one plain-English line above every function/step.
- Conventional commits; one logical change per commit; no secrets/artifacts.
- The suite is the collected tree `hypergraph-easy-library/tests` only.

## Review Focus

- Coordinate space: mouse/hit tests must use the same viewport-relative space for active-tab nodes and container windows (pinned in Tasks 5–6 via fake rects).
- X-button close is event-less in tests: reconciliation must mark the box closed and persist (Task 4).
- Reopening after a move must land at the moved position (Task 3 + existing follow test updated in Task 1).
- Rendering without a render pass draws zero-sized rects (Task 2 pins visibility transitions).
- Non-container boxes (groups) must never produce a window (existing `container_canvas is None` guard; Task 5's menu branch must handle absence).

---

### Task 1: The container becomes a floating, titled window

**Files:**
- Modify: `editor/window.py` (`_open_container` ~line 148, `_draw_node` ~line 340)
- Test: `hypergraph-easy-library/tests/unit/test_window.py`

**Interfaces:**
- Consumes: existing `_open_container(canvas: Canvas, box_id: str) -> str | None`, `_CONTAINER_VIEWS`, `_render_container`, `_close_container`.
- Produces: `_open_box_label(element: Element) -> str` — returns the open-box text `f"▼ {element.kind}: {_box_text(element)} ({int(w)}×{int(h)})"`; `_draw_node` calls it for open boxes and the container window uses it as its title.

- [ ] **Step 1: Write the failing test** — `test_open_container_window_takes_the_boxs_label_and_floats`: open a container for a folder box `sub`; assert `dpg.get_item_configuration(f"container-{box_id}")["label"] == f"▼ box: sub ({int(w)}×{int(h)})"`, that the window is NOT among the primary window's children (`dpg.get_item_children(_STATE["window_tag"], 1)` does not contain the tag), and that the window has the open-box green theme bound (`dpg.get_item_theme(window_tag) != 0`).

- [ ] **Step 2: Run test to verify it fails** — `.venv/bin/pytest hypergraph-easy-library/tests/unit/test_window.py::test_open_container_window_takes_the_boxs_label_and_floats -q` → FAIL (label is `""`/None; window nested as child_window).

- [ ] **Step 3: Implement** — add `_open_box_label(element)` (uses existing `_box_text`); in `_open_container` replace `with dpg.child_window(parent=parent_tag, tag=window_tag)` with `with dpg.window(label=_open_box_label(box), tag=window_tag, pos=[box.presentation.x, box.presentation.y])`; drop the `dpg.set_item_pos` after creation (keep it in the refresh branch); apply the open-box look: new `_apply_open_box_window_theme(window_tag)` builds one window theme (title bar tinted the open-box green, `[60, 80, 60]`, theme built once and reused like `THEME_OPEN_BOX`) and binds it; `_draw_node`'s open-box branch calls `_open_box_label`.

- [ ] **Step 4: Run test to verify it passes** — the new test AND the whole `test_window.py` file: `.venv/bin/pytest hypergraph-easy-library/tests/unit/test_window.py -q` → all pass (existing position and follow-on-refresh assertions must still hold).

- [ ] **Step 5: Commit** — `git add editor/window.py hypergraph-easy-library/tests/unit/test_window.py && git commit -m "feat(editor): open containers as movable floating windows with the box's label"`.

### Task 2: While open, the box leaves the canvas

**Files:**
- Modify: `editor/window.py` (`_render_canvas`)
- Test: `hypergraph-easy-library/tests/unit/test_window.py`

**Interfaces:**
- Consumes: `_CONTAINER_VIEWS` (box_id keys), `_build_root_tab_window`, `_open_container`, `_close_container`.
- Produces: render filter — no function added; later tasks rely on the closed→shown/open→hidden invariant.

- [ ] **Step 1: Write the failing test** — `test_open_container_hides_the_box_node_until_closed`: build the root tab over a canvas with folder box `sub`; `_open_container`; `_redraw()`; assert the box node tag does not exist; `_close_container`; `_redraw()`; assert the box node tag exists again.

- [ ] **Step 2: Run test to verify it fails** → FAIL (box node still drawn while the view is open).

- [ ] **Step 3: Implement** — in `_render_canvas`, before `_draw_node`: skip elements where `element.kind == "box" and element.id in _CONTAINER_VIEWS` (one commented line: "the box is currently its container window, so the canvas shows nothing").

- [ ] **Step 4: Run test to verify it passes** — new test + `./tasks.sh test` → green (open-as-tab flow must NOT hide: tabs don't touch `_CONTAINER_VIEWS`).

- [ ] **Step 5: Commit** — `test(editor): hide a box on its canvas while its container window is open`.

### Task 3: Moving the window writes the position back into the box

**Files:**
- Modify: `editor/window.py` (`_open_container`, new `_on_container_window_deactivated`, `_sync_container_position`; add `"owner": canvas` to `_CONTAINER_VIEWS` entries)
- Test: `hypergraph-easy-library/tests/unit/test_window.py`

**Interfaces:**
- Consumes: Task 1's window; `actions.save_canvas(canvas)`.
- Produces: `_sync_container_position(box_id: str) -> None` — reads `dpg.get_item_pos(f"container-{box_id}")` into `box.presentation.x/y` and saves the owner canvas; Task 4/6 call this state indirectly.

- [ ] **Step 1: Write the failing test** — `test_moving_the_container_window_moves_the_box_and_persists`: open the container; `dpg.set_item_pos(window_tag, [120.0, 80.0])`; call `window._sync_container_position(box_id)`; assert `box.presentation.x == 120.0 and box.presentation.y == 80.0`; then reload the canvas from disk (the same `load`/`store` import `editor/actions.py` uses, saved path = the tmp folder) and assert the position survived the reload.

- [ ] **Step 2: Run test to verify it fails** → FAIL (`_sync_container_position` missing / position stale).

- [ ] **Step 3: Implement** — `_sync_container_position(box_id)`; `_on_container_window_deactivated(sender, app_data)` resolves the item id to the window alias and calls the sync; in `_open_container` bind an `item_handler_registry` (`tag=f"ih-container-{box_id}"`, one `add_item_deactivated_handler`) to the window; store `"owner": canvas` in the view dict.

- [ ] **Step 4: Run test to verify it passes** — new test + full `./tasks.sh test` → 125+ green (deactivated events are programmatically untestable in DPG; the sync function is the tested contract).

- [ ] **Step 5: Commit** — `feat(editor): container window drags write the box position back and persist it`.

### Task 4: X-close reconciliation

**Files:**
- Modify: `editor/window.py` (new `_reconcile_container_views`; call it at the top of `_on_mouse_release`)
- Test: `hypergraph-easy-library/tests/unit/test_window.py`

**Interfaces:**
- Consumes: Task 3's `"owner"` key.
- Produces: `_reconcile_container_views() -> None` — for every tracked view whose `window_tag` no longer exists: drop `_CONTAINER_VIEWS[box_id]`, then `actions.close_container(owner, box_id)` and `actions.save_canvas(owner)`.

- [ ] **Step 1: Write the failing test** — `test_closing_the_container_window_returns_the_box_to_the_canvas`: open the container; simulate the X by `dpg.delete_item(window_tag)`; call `window._reconcile_container_views()`; assert `box_id not in _CONTAINER_VIEWS`, `box.box["representation"] == "closed"`, and after a reload from disk the box is still closed.

- [ ] **Step 2: Run test to verify it fails** → FAIL (stale view entry, box stays open).

- [ ] **Step 3: Implement** — `_reconcile_container_views()` as specified (guard: return early when `_CONTAINER_VIEWS` is empty); call it from `_on_mouse_release` (they reload at the same rhythm today).

- [ ] **Step 4: Run test to verify it passes** — new test + `./tasks.sh test` → green.

- [ ] **Step 5: Commit** — `feat(editor): reconcile container views the user closed with the X button`.

### Task 5: Right-click on the window frame offers the element menu

**Files:**
- Modify: `editor/window.py` (`_element_menu_items`, `_on_right_click`)
- Test: `hypergraph-easy-library/tests/unit/test_window.py`

**Interfaces:**
- Consumes: `_show_element_menu(hit_element_id, (mx, my))`; `_close_container(canvas, box_id)`; Task 3's `"owner"`.
- Produces: menu contract — when `element.id in _CONTAINER_VIEWS`, `_element_menu_items` returns exactly `[("Close Container", callback)]` whose callback closes the view.

- [ ] **Step 1: Write the failing test** — `test_element_menu_of_an_open_container_offers_close_container`: open the container; assert labels == `["Close Container"]` and invoking the callback destroys the view and closes the box (assert both).
- [ ] **Step 2: Run to verify FAIL** (menu currently offers Open in Tab/Open Container labels).
- [ ] **Step 3: Write the second failing test** — `test_right_click_on_the_container_window_frame_gets_the_element_menu`: fake rects — window rect `get_item_rect_min→(0,0)` / `get_item_rect_size→(400,400)`, its drawn nodes a 50×50 rect at (100,100); mouse (20,20); call `_on_right_click(None, None)`; assert `_STATE.get("menu_element_id") == box_id` (element menu, not the canvas menu). Run → FAIL.
- [ ] **Step 4: Implement** — `_element_menu_items` early branch for open container views; `_on_right_click` after the active-tab node loop: for each tracked view, if the mouse is inside the window rect and outside every view-node rect, `_show_element_menu(box_id, (mx, my))` and return only then fall through to the canvas menu.
- [ ] **Step 5: Run both tests** → PASS; `./tasks.sh test` green.
- [ ] **Step 6: Commit** — `feat(editor): context menu on the container window closes it`.

### Task 6: Double-click on the window frame closes it

**Files:**
- Modify: `editor/window.py` (`_handle_global_double_click`)
- Test: `hypergraph-easy-library/tests/unit/test_window.py`

**Interfaces:**
- Consumes: Task 5's routing rules (same rect logic, this time for double-click); Task 2's reinstate invariant.

- [ ] **Step 1: Write the failing test** — `test_double_click_on_the_container_window_frame_closes_it` (fake rects as Task 5, mouse (20,20)): `_handle_global_double_click(None, None)` → `box_id not in _CONTAINER_VIEWS`, `representation == "closed"`, box node visible again after `_redraw()`.

- [ ] **Step 2: Run to verify FAIL** (the handler returns on `hit_id is None` and does not know about container windows).

- [ ] **Step 3: Implement** — in `_handle_global_double_click`, after `if hit_id is None` does NOT return: route through the same container-window check as Task 5 (mouse inside window, outside hosted nodes → `_close_container(owner, box_id)`), then return; keep plain `return` when the click lands over a hosted node.

- [ ] **Step 4: Run test to verify it passes** — new test + `./tasks.sh test` → green (active-tab box double-click behaviour unchanged: the open-as-tab flow does not involve `_CONTAINER_VIEWS`).

- [ ] **Step 5: Commit** — `feat(editor): double-clicking the container window closes it back into a box`.

### Task 7: Docs and state sync

**Files:**
- Modify: `MANUAL_TESTS.md`, `PROJECT_STATE.md`, `NEXT_STEPS.md`, new `work_logs/…task-container-window.md`, spec/plan docs committed with Task 1.

- [ ] **Step 1: Add MANUAL_TESTS Gherkin scenarios** — open container → window floats/labeled; drag window → reopen lands moved; double-click frame → box returns; X → same; right-click frame → Close Container.
- [ ] **Step 2: Sync PROJECT_STATE/NEXT_STEPS** (checklist, phase note, backlog) with commit ids and the suite count.
- [ ] **Step 3: `./tasks.sh test`** → green, then commit `docs(state): record the container-window arc`.
