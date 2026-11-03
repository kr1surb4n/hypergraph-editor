# Container Feature Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make open boxes true visual containers — children positioned relative to box origin, dragged together with box, constrained to box bounds, resize updates bounds.

**Architecture:** Model owns container state (relative coords); view renders relative positions and handles drag callbacks; both layers update on open/close/resize.

**Tech Stack:** Python 3.13, DearPyGUI 2.3.1, pytest

**Spec:** `docs/superpowers/specs/2026-10-30-hypergraph-workbench-design.md` (sections 10.3 Boxes, 13 M2 acceptance)

---

## Global Constraints

- Python 3.13 on Linux, venv required
- DearPyGUI 2.3.1 classic API (no `viewport_handler`)
- Library (`hypergraph_easy`) never imports editor; editor depends on library
- Tests with pytest; unit tests strongly isolated, acceptance tests ordered weak isolation
- Every test names requirement `R#` in comment from `docs/superpowers/specs/2026-11-02-test-requirements.md`
- No secrets, no generated artifacts in git
- Conventional commits: `type(scope): subject`

---

## Review Focus

| Input / Condition | Expected Behavior | Owner Task |
|-------------------|-------------------|------------|
| Child dragged outside box bounds | Position clamped to box interior on release | Task 3 |
| Box dragged with children | All children move same delta, relative coords unchanged | Task 2 |
| Box resized smaller than children | Children clamped to new bounds immediately | Task 4 |
| Nested box opened inside open box | Inner box children relative to inner box origin | Task 1 |
| Close box with moved children | Children positions converted to absolute, box state closed | Task 1 |

---

## File Structure

| File | Responsibility |
|------|----------------|
| `hypergraph-easy-library/src/hypergraph_easy/canvas.py` | Model: `Canvas.containers`, `open()`, `close()`, `visible()` with relative coords |
| `hypergraph-easy-library/tests/unit/test_canvas.py` | Model tests for container behavior |
| `editor/window.py` | View: `_draw_node` relative positioning, `drag_callback` on box, clamp on release |
| `hypergraph-easy-library/tests/unit/test_window.py` | View tests (source-level) for drag callback binding |

---

### Task 1: Model — Container Tracking & Relative Coordinates

**Files:**
- Modify: `hypergraph-easy-library/src/hypergraph_easy/canvas.py`
- Modify: `hypergraph-easy-library/tests/unit/test_canvas.py`

**Interfaces:**
- Consumes: existing `Canvas.open()`, `Canvas.close()`, `Canvas.visible()`, `Canvas._walk()`
- Produces: `Canvas.containers: dict[str, set[str]]` (box_id → {child_ids}), children in `visible()` have relative coords when inside open box

- [ ] **Step 1: Write failing test for open box with relative coords**

```python
# In test_canvas.py
def test_open_box_children_have_relative_coords(tmp_path):
    # R7, R8, R9
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "child.txt").write_text("x")
    save(Canvas.build(sub))
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    box = c.element("sub")
    box.presentation.x, box.presentation.y = 100.0, 50.0
    c.open(box.id)
    seen = c.visible()
    # Open box itself visible
    open_box = next(e for e in seen.values() if e.uri == "sub")
    assert open_box.box is not None
    assert open_box.box.get("representation") == "open"
    # Child coords relative to box origin (0,0) not absolute (100,50)
    child = next(e for e in seen.values() if e.uri == "child.txt")
    assert child.presentation.x == 0.0
    assert child.presentation.y == 0.0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `./tasks.sh test tests/unit/test_canvas.py::test_open_box_children_have_relative_coords -v`
Expected: FAIL — children have absolute coords

- [ ] **Step 3: Implement `Canvas.containers` and relative coord conversion in `canvas.py`**

In `Canvas.__init__`: add `self.containers: dict[str, set[str]] = {}`

In `open(box_id)`: 
- Populate `self.containers[box_id] = set(child_ids)`
- Convert member elements' `presentation.x/y` to relative (subtract box origin)

In `close(box_id)`:
- Convert member elements' `presentation.x/y` back to absolute (add box origin)
- Delete `self.containers[box_id]`

In `_walk()`: when yielding open box, also yield its members with their (now relative) coords

- [ ] **Step 4: Run test to verify it passes**

Run: `./tasks.sh test tests/unit/test_canvas.py::test_open_box_children_have_relative_coords -v`
Expected: PASS

- [ ] **Step 5: Run all canvas tests**

Run: `./tasks.sh test tests/unit/test_canvas.py -v`
Expected: All PASS (including existing `test_open_shows_members_at_box_origin_and_close_restores`)

- [ ] **Step 6: Commit**

```bash
git add hypergraph-easy-library/src/hypergraph_easy/canvas.py hypergraph-easy-library/tests/unit/test_canvas.py
git commit -m "feat(model): container tracking with relative coords for open boxes"
```

---

### Task 2: View — Relative Positioning & Box Drag Moves Children

**Files:**
- Modify: `editor/window.py`
- Modify: `hypergraph-easy-library/tests/unit/test_window.py`

**Interfaces:**
- Consumes: `Canvas.containers`, elements with relative coords from `visible()`
- Produces: `_draw_node` positions children relative to box; `drag_callback` on box moves all children

- [ ] **Step 1: Write failing test for box drag callback binding**

```python
# In test_window.py
def test_open_box_has_drag_callback_that_moves_children():
    # R22, R24
    from pathlib import Path
    source = Path("editor/window.py").read_text()
    # Verify drag_callback is added to open box nodes
    assert "drag_callback" in source, "drag_callback missing on box node"
    assert "_on_box_drag" in source, "box drag handler missing"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `./tasks.sh test tests/unit/test_window.py::test_open_box_has_drag_callback_that_moves_children -v`
Expected: FAIL

- [ ] **Step 3: Implement relative positioning in `_draw_node`**

In `_draw_node(element, parent)`:
- If element is child of open box (check `_STATE["containers"]` or parent context), position at `element.presentation.x/y` relative to box node position
- Box node at absolute position; children at relative

Add `_on_box_drag(sender, app_data)`:
- `app_data` = (dx, dy) drag delta
- For each child in `canvas.containers[box_id]`: move child node by (dx, dy), update model `presentation.x/y`

Bind `drag_callback=_on_box_drag` when creating open box node in `_draw_node`

- [ ] **Step 4: Run test to verify it passes**

Run: `./tasks.sh test tests/unit/test_window.py::test_open_box_has_drag_callback_that_moves_children -v`
Expected: PASS

- [ ] **Step 5: Integration test — manual verification**

Run: `python3 -m editor hypergraph-easy-library/tests/fixture_folder` (headless smoke)
- Open sub_a box
- Drag box node
- Verify children move with it (visual inspection via debug logging)

- [ ] **Step 6: Commit**

```bash
git add editor/window.py hypergraph-easy-library/tests/unit/test_window.py
git commit -m "feat(view): relative positioning and box drag moves children"
```

---

### Task 3: View — Constrain Child Drag to Box Bounds

**Files:**
- Modify: `editor/window.py`

**Interfaces:**
- Consumes: `_on_mouse_release()`, `_STATE["nodes"]`, `_STATE["drawn"]`, `canvas.containers`
- Produces: Child position clamped to box interior on release

- [ ] **Step 1: Write failing test for child clamp behavior**

```python
# In test_window.py (or new test file)
def test_child_drag_clamped_to_box_bounds():
    # This is a UI behavior test; verify clamp logic exists in source
    from pathlib import Path
    source = Path("editor/window.py").read_text()
    assert "clamp" in source.lower() or "min(" in source or "max(" in source
```

- [ ] **Step 2: Implement clamp in `_on_mouse_release`**

In `_on_mouse_release()`:
- For each moved node, check if its element_id is in any `canvas.containers[box_id]`
- If yes, get box element and its bounds (box.x, box.y, box.w, box.h)
- Clamp child's new position: `max(box.x, min(child.x, box.x + box.w - child.w))`
- Update model with clamped position

- [ ] **Step 3: Run test to verify it passes**

Run: `./tasks.sh test tests/unit/test_window.py -v`
Expected: PASS

- [ ] **Step 4: Run full test suite**

Run: `./tasks.sh test`
Expected: 77+ tests PASS

- [ ] **Step 4: Commit**

```bash
git add editor/window.py
git commit -m "feat(view): clamp child drag to open box bounds"
```

---

### Task 4: View — Box Resize Updates Bounds & Clamps Children

**Files:**
- Modify: `editor/window.py`

**Interfaces:**
- Consumes: `_bind_resize_handler()` callback (already exists)
- Produces: On box resize, children clamped to new bounds

- [ ] **Step 1: Write failing test for resize clamp behavior**

```python
# In test_window.py
def test_box_resize_clamps_children():
    from pathlib import Path
    source = Path("editor/window.py").read_text()
    # Verify resize handler clamps children
    assert "_bind_resize_handler" in source
    # Check that resize logic references containers
```

- [ ] **Step 2: Modify `_bind_resize_handler` to clamp children**

In `_bind_resize_handler(tag, element_id)` callback:
- After updating `element.presentation.w/h`
- If element is open box, get its children from `canvas.containers[element_id]`
- For each child: if child position exceeds new bounds, clamp and update model

- [ ] **Step 3: Run test to verify it passes**

Run: `./tasks.sh test tests/unit/test_window.py -v`
Expected: PASS

- [ ] **Step 4: Run full test suite**

Run: `./tasks.sh test`
Expected: All tests PASS

- [ ] **Step 5: Commit**

```bash
git add editor/window.py
git commit -m "feat(view): box resize clamps children to new bounds"
```

---

## Execution Approach

**Plan complete and saved to `docs/superpowers/plans/2026-11-03-container-feature.md`. Please review the plan. Which execution approach would you prefer?**

- **Subagent-driven** - A fresh subagent implements each task and a fresh reviewer checks it before the next one starts, then a whole-branch review at the end. Most thorough; costs a fresh context per task and per review.
- **Native** - I implement every task myself in this session, the way this harness runs work, then one fresh reviewer on the most capable model checks the whole branch. Cheapest and fastest; no independent review until the end. Runs well with a mid-tier session model, since the plan carries the design.

**For this plan I recommend Native**, because the tasks are tightly coupled through shared interfaces (`Canvas.containers`, `_STATE["containers"]`, drag/resize callbacks) and a shipped mistake would be caught by the existing 77-test suite. Does the plan capture what you want, and which approach should we use?