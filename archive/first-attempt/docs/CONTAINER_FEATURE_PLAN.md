# Container Feature Plan — Box as Visual Container with Bounded Children

## Problem Statement

Currently, when a box is opened:
- The box node disappears from view (replaced by its children)
- Children appear at absolute positions offset by box origin
- No visual containment, no bounding, no group drag

**Desired behavior:**
- Open box stays visible as a container node with distinct theme
- Children appear **inside** the box's visual bounds (positioned relative to box origin)
- Dragging the box moves all contained children together
- Children constrained to box bounds when dragged
- Box resize updates bounds, children reflow or stay constrained
- Close collapses children back into single box node

---

## Technical Approach

### 1. Model Changes (canvas.py)

Add container tracking to `Canvas`:
```python
# In Canvas class
def __init__(self, ...):
    self.containers: dict[str, set[str]] = {}  # box_id -> {child_ids}
```

When opening a box:
- Build container map: `self.containers[box_id] = set(child_ids)`
- Children's presentation coordinates become **relative to box origin**

When closing a box:
- Convert children's relative coords back to absolute
- Clear container entry

### 2. View Changes (window.py)

#### A. Position children relative to container
In `_draw_node()`:
```python
if element.kind == "box" and element.box and element.box.get("representation") == "open":
    # This is a container - draw it, then its children
    # Children already have relative coords from model
```

#### B. Box drag moves children
Add `drag_callback` to box nodes:
```python
def _on_box_drag(sender, app_data):
    # app_data = (dx, dy) or similar
    box_id = _STATE["nodes"][sender]
    for child_id in canvas.containers.get(box_id, []):
        child_tag = f"node-{child_id}"
        x, y = dpg.get_item_pos(child_tag)
        dpg.set_item_pos(child_tag, [x + dx, y + dy])
        # Update model positions
```

#### C. Constrain child drag to box bounds
In `_on_mouse_release()` (or per-node drag callback):
```python
if element_id in any_container:
    box = container_of(element_id)
    # Clamp child position to box bounds
    child_x = max(box_x, min(child_x, box_x + box_w - child_w))
    child_y = max(box_y, min(child_y, box_y + box_h - child_h))
```

#### D. Visual container theme (already done)
- Green-tinted background, outline
- Label shows dimensions

---

## Implementation Steps

### Phase 1: Model — Container Tracking
1. Add `containers` dict to `Canvas`
2. On `open(box_id)`: populate `containers[box_id]` with member IDs, convert children to relative coords
3. On `close(box_id)`: convert children back to absolute, clear entry
4. Update `visible()` to return children with relative coords when inside open box
5. Tests: `test_open_shows_members_at_box_origin_and_close_restores` needs update

### Phase 2: View — Relative Positioning
1. Modify `_draw_node` to handle container children with relative coords
2. Box node position = absolute; children positions = relative to box
3. When box dragged, move children via `drag_callback`
4. Theme open boxes as containers (done)

### Phase 3: View — Drag Constraints
1. Add per-node `drag_callback` for children inside containers
2. Clamp position to container bounds
3. On release, save clamped position to model

### Phase 4: Box Resize → Bounds Update
1. Resize handler (already exists) updates `element.presentation.w/h`
2. On resize, clamp existing children to new bounds
3. Optionally: auto-layout children (grid/pack) on resize

---

## Key Design Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Coordinate system | Children relative to box origin | Model owns truth; view just renders |
| Drag handling | `drag_callback` on box node | Native DPG, fires during drag |
| Constraint timing | On release (`_on_mouse_release`) | Simpler than per-frame clamp |
| Nested containers | Support recursively | Box-in-box already works in model |
| Visual clipping | No native clipping; rely on positioning | DPG node_editor has no clip rect |

---

## Affected Files

| File | Changes |
|------|---------|
| `hypergraph-easy-library/src/hypergraph_easy/canvas.py` | Container tracking, relative coords |
| `hypergraph-easy-library/tests/unit/test_canvas.py` | Update expectations for open box visibility |
| `editor/window.py` | `_draw_node` relative coords, drag callbacks, constraints |

---

## Test Scenarios (from MANUAL_TESTS.md)

**Updated expectations:**

| Scenario | Old Expectation | New Expectation |
|----------|-----------------|-----------------|
| Open sub_a box | Box disappears, children appear at box origin | Box stays as container (▼), children appear inside |
| Close restores box | Box reappears at original position | Box collapses, children positions saved relative |

---

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| DPG `drag_callback` API unclear | Prototype first; fallback to global mouse release |
| Nested containers complex | Start with single level; extend recursively |
| Performance with many children | Batch position updates; only move visible children |
| Coordinate drift | Always sync from model on `_redraw()` |

---

## Next Steps

1. **Prototype** `drag_callback` behavior in isolation
2. Implement Phase 1 (model container tracking)
3. Implement Phase 2 (relative positioning in view)
4. Implement Phase 3 (drag constraints)
5. Update manual test expectations in `MANUAL_TESTS.md`
6. Run full test suite