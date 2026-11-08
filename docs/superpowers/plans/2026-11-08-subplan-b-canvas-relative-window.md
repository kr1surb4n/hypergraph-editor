# Sub-Plan B: Canvas-Relative Position for Child Window — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the floating container window's position canvas-relative, so it follows the canvas when the canvas scrolls/pans, while drag-end write-back stores canvas-relative coordinates.

**Architecture:** The active tab's node editor is the scroll owner; `dpg.get_x_scroll` / `dpg.get_y_scroll` read its offset. `_get_canvas_scroll()` returns it; `_open_container` positions the window at `box.presentation` (canvas-relative) + scroll; `_sync_container_position` writes screen position − scroll back as canvas-relative.

**Tech Stack:** Python 3.13.5, DearPyGUI 2.3.1 (no render headless — fake-layout seam via monkeypatched `get_item_rect_min/size`, `get_mouse_pos`, scroll getters), pytest, `tasks.sh test` gate.

**Spec:** `2026-11-08-entity-representations.md` (Sub-plan B), design `docs/superpowers/specs/2026-11-08-container-window-design.md`.

## Global Constraints

- DearPyGUI 2.3.1 cannot render headless (segfaults without viewport); tests fake item rects/mouse/scroll via monkeypatch.
- Unit tests: isolated (`tmp_path`, no shared state), behavior-based, no tautologies; gate `./tasks.sh test` before any commit.
- Conventional commits: `type(scope): subject`.

## Review Focus

Failure modes the spec implies but no task's tests exercise yet — one line each, with the owning task adding the pinning test:

1. Scroll owner ambiguity — which item the canvas scroll is read from (active tab editor vs. container editor); owning task: Task 1.
2. Write-back comparison — `_sync_container_position` must compare *screen* position against screen-space expectation, not raw box coords; owning task: Task 3.
3. Window reposition on refresh — `_open_container`'s re-open branch must also apply scroll+offset; owning task: Task 2.
4. Scroll values before first layout — zero scroll before any render; owning task: Task 1/2.
5. Drag end outside container — write-back only for container windows; owning task: Task 3.

---

## Task 1: Add `_get_canvas_scroll()` helper

**Files:**
- Modify: `editor/window.py` (near `_absolute_draw_pos` / `_open_container`)
- Test: `hypergraph-easy-library/tests/unit/test_window.py`

**Interfaces:**
- Consumes: `_get_active_tab_state()` (already returns tab state with `editor`)
- Produces: `_get_canvas_scroll() -> tuple[float, float]`

- [ ] **Step 1: Write the failing test**

```python
def test_canvas_scroll_defaults_to_zero_without_a_tab(...)
def test_canvas_scroll_reads_the_active_tab_editor_scroll(...)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest hypergraph-easy-library/tests/unit/test_window.py -q -k canvas_scroll`
Expected: FAIL (function not defined)

- [ ] **Step 3: Implement `_get_canvas_scroll()`**

```python
def _get_canvas_scroll() -> tuple[float, float]:
    """Return (x, y) scroll offset of the active tab's canvas."""
    tab_state = _get_active_tab_state()
    if tab_state is None:
        return (0.0, 0.0)
    editor = tab_state["editor"]
    return (dpg.get_x_scroll(editor), dpg.get_y_scroll(editor))
```

- [ ] **Step 4: Run test to verify it passes**

- [ ] **Step 5: Commit**

## Task 2: Position container window at canvas-relative pos + scroll

**Files:**
- Modify: `editor/window.py` (`_open_container` create + refresh branches)
- Test: `hypergraph-easy-library/tests/unit/test_window.py`

**Interfaces:**
- Consumes: `_get_canvas_scroll() -> tuple[float, float]` (Task 1)
- Produces: container window drawn at canvas-relative box pos + scroll

- [ ] **Step 1: Write the failing test**

```python
def test_open_container_window_lands_on_canvas_relative_pos_plus_scroll(...)
# box at (100, 200); fake scroll (30, 50) -> window pos must be [130, 250]
```

- [ ] **Step 2: Run test to verify it fails**

- [ ] **Step 3: Implement** — replace both `pos=[box.presentation.x, ...]` and refresh `set_item_pos` with scroll+offset.

- [ ] **Step 4: Run test to verify it passes**

- [ ] **Step 5: Commit**

## Task 3: Write canvas-relative coords back on drag end

**Files:**
- Modify: `editor/window.py` (`_sync_container_position`)
- Test: `hypergraph-easy-library/tests/unit/test_window.py`

**Interfaces:**
- Consumes: `_get_canvas_scroll() -> tuple[float, float]` (Task 1)
- Produces: box presentation stores canvas-relative coords after drag end

- [ ] **Step 1: Write the failing test**

```python
def test_moving_container_window_writes_canvas_relative_back(...)
# window moved to screen (150, 260) with scroll (30, 50) -> box gets (120, 210)
```

- [ ] **Step 2: Run test to verify it fails**

- [ ] **Step 3: Implement** — read screen pos, subtract scroll, write back; equality check must compare in screen space.

- [ ] **Step 4: Run test to verify it passes**

- [ ] **Step 5: Commit**

## Task 4: Full suite, docs/state, commit

- [ ] Run `./tasks.sh test` → full suite green.
- [ ] Update design doc status (Sub-plan B → completed), `PROJECT_STATE.md`, `NEXT_STEPS.md`, work log.
- [ ] Commit docs/state.

## Task 5: Follow open container windows when the canvas scrolls

**Goal:** After Sub-plan B positioned windows at open time, the window must also move while the user pans the main canvas — it stays anchored to its logical canvas position.

**Files:**
- Modify: `editor/window.py` (`_on_canvas_scroll`, `open_canvas`)
- Test: `hypergraph-easy-library/tests/unit/test_window.py`

- [ ] **Step 1: Write the failing test**

```python
def test_open_container_window_follows_a_canvas_scroll(tmp_path, monkeypatch):
    # open container at box (100, 200) + scroll (30, 50) -> window at (130, 250)
    # move scroll -> call window._on_canvas_scroll(None, None)
    # assert window now at box + new scroll
```

- [ ] **Step 2: Run test to verify it fails**

- [ ] **Step 3: Implement** `_on_canvas_scroll(sender, app_data)` repositioning open container views, and register `dpg.add_item_scroll_handler(parent=..., callback=_on_canvas_scroll)` in `open_canvas`.

- [ ] **Step 4: Run test to verify it passes**

- [ ] **Step 5: Commit**

---

## Self-Review (writing-plans checklist)

1. **Spec coverage:** Sub-plan B requires: `_get_canvas_scroll`, `_open_container` conversion, `_sync_container_position` conversion, state exposure. Tasks 1–3 cover all; Task 4 closes.
2. **Step scan:** each task's steps are one action with checkable results; code bodies only where signature/tests don't decide (scroll read, pos arithmetic are decided by spec).
3. **Type consistency:** `_get_canvas_scroll() -> tuple[float, float]` consistent across tasks.
4. **Review Focus:** all five lines map to owning tasks (1, 3, 2, 1/2, 3).
5. **Proportion:** plan is tasks + header, not a transcript of the program.

No gaps found in the plan against the spec.
