# Group-Element & Container Architecture — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement the group-element architecture: real-canvas group-boxes (hide/show + drag-constrain), container views (`child_window` + `node_editor`) for boxes/folders, and virtual-node cross-container relations, with context-menu-driven opening (open in tab / open container) and no tabs in child windows.

**Architecture:** Group-boxes are `box` elements on the real canvas (`box.group_mode="group"`, `data.group_id` for members) with hide/show and drag-constrain behaviour. Container views open in a `child_window` hosting a `node_editor` and render the target folder's contents as virtual elements; they never create tabs. Cross-container relations use virtual nodes (DPG nodes whose `user_data` points at a real element elsewhere). Both paths are context-menu driven; tabs remain for full-canvas view of a box's child canvas.

**Tech Stack:** Python 3.13, DearPyGUI 2.3.1, pytest, `tasks.sh test` gate.

**Spec:** `docs/superpowers/specs/2026-11-06-group-box-container-design.md`

## Global Constraints

- `./tasks.sh test` must be green before any commit.
- DearPyGUI `node_editor` cannot nest inside `node_editor`; links cannot cross editor instances.
- `child_window` is the required container surface for container views; no tabs inside child windows.
- Group-boxes live strictly on the real canvas; no child windows or child canvases.
- Elements live on the real canvas unless explicitly inside a container view.

## Review Focus

1. Context menu mapping: canvas background → Add Note; element → Open in tab / Open container / Close / Take Out / Put / Close Container. A wrong mapping would let context menus create phantom elements or swallow container actions.
2. Drag semantics: inside a group-box drag must clamp to its rect; drag out clears `data.group_id` and snaps back to main-canvas coords. A missed clamp means elements escape the group box.
3. Virtual-node integrity: take-out/put must create virtual nodes whose `user_data` points at the real element; dropping must not delete the real element.

---

### Task 1: Model fields and canvas helpers for group-box / container

**Files:**
- Create: none new.
- Modify: `hypergraph-easy-library/src/hypergraph_easy/model.py` (Element box/data keys), `hypergraph-easy-library/src/hypergraph_easy/canvas.py` (group_members, is_group_box, container_canvas).

**Interfaces:**
- Consumes: `Element` dataclass fields (`box`, `data`, `kind`, `presentation`).
- Produces: `Element.box["group_mode"]`, `Element.data["group_id"]`, `Element.box["canvas_id"]`, `Element.data["container_tag"]`, `Canvas.group_members(box_id) -> list[Element]`, `Canvas.is_group_box(element_id) -> bool`, `Canvas.container_canvas(box_id) -> Canvas | None`.

- [x] **Step 1: Write the failing tests** for new helpers.

```python
# hypergraph-easy-library/tests/unit/test_canvas.py
def test_group_members_returns_only_members_of_group(tmp_path): ...
def test_is_group_box_detects_group_mode(tmp_path): ...
def test_container_canvas_returns_child_for_folder_box(tmp_path): ...
```

- [x] **Step 2: Run test to verify it fails**

Run: `./tasks.sh test`
Expected: FAIL (helpers not defined).

- [x] **Step 3: Implement**

Edit `Element` handling in `model.py` to keep unknown/extra keys, add helpers in `Canvas`.

> Note: `Element.to_dict/from_dict` already carries `data`/`box` wholesale and preserves
> unknown keys via `extra`, so no `model.py` edit was needed. `model.py` was checked, not skipped.

- [x] **Step 4: Run tests and make them pass.**

- [x] **Step 5: Commit** — `cfe8844` `feat(canvas): group-box detection and container-canvas helpers`

```bash
git add hypergraph-easy-library/src/hypergraph_easy/model.py hypergraph-easy-library/src/hypergraph_easy/canvas.py hypergraph-easy-library/tests/unit/test_canvas.py
git commit -m "feat(canvas): add group-box and container helpers"
```

---

### Task 2: Actions for group / take-out / put / container open-close

**Files:**
- Create: none new.
- Modify: `editor/actions.py`.

**Interfaces:**
- Consumes: `Canvas.group_members`, `Canvas.is_group_box`, `Canvas.container_canvas`, `Element.box/data`.
- Produces: `actions.make_group_box(canvas, member_ids, name, x, y) -> str`, `actions.ungroup_group(canvas, group_box_id) -> None`, `actions.take_out(canvas, element_id, container_box_id) -> None`, `actions.put(canvas, element_id, container_box_id) -> None`, `actions.open_container(canvas, box_id) -> None`, `actions.close_container(canvas, box_id) -> None`. (Signatures ratified 2026-11-07 after the code review: `take_out` gained the validated `container_box_id`, `close_container` keys on the persisted box id.)

- [x] **Step 1: Write the failing tests.**

```python
# editor/tests/... or hypergraph-easy-library/tests/unit for actions
def test_make_group_box_creates_group_mode(tmp_path): ...
def test_take_out_does_not_move_real_element_but_creates_bridge(tmp_path): ...
```

- [x] **Step 2: Run test to verify it fails.**

- [x] **Step 3: Implement actions.**

- [x] **Step 4: Run tests to make them pass.**

- [x] **Step 5: Commit.** — `f4b0fda` `feat(actions): guarded group-box actions with directional bridges`

> **Plan deviations (ratified 2026-11-07, after code review):**
> - `take_out(canvas, element_id, container_box_id)` — the plan's `(canvas, element_id)`
>   carried no container argument; the extra argument selects the container to bridge
>   towards and is validated (`container_canvas` must resolve).
> - `close_container(canvas, box_id)` — the plan's `close_container(canvas, container_tag)`
>   keyed on a transient GUI tag; box ids are the persisted identity, so the action
>   closes by box id and the GUI resolves its own tag separately.
> - Bridges record `{"container": box_id, "direction": "out"|"in"}` dicts instead of a
>   bare container-id list: take-out and put are semantic opposites and Task 6 needs the
>   direction to know which surface hosts the virtual node.

---

### Task 3: Group-box rendering and drag behaviour on the real canvas

> **From the 2026-11-07 code review — expectations this task must cover:**
> 1. Dragging a group-box frame moves its members with it. Right now `_on_mouse_release`
>    only calls `actions.drag` on the group box, so members stay behind; that is a bug,
>    not a deferred nicety, because the working tree already made group frames draggable.
> 2. `_draw_node` matches group-boxes before the plain `free:` check (landed in `f6a744a`,
>    label shows the member count instead of raw member ids).
> 3. Drag clamping for group members (`test_drag_inside_group_box_clamps`) stays in this
>    task even though dragging the frame itself already works.
> 4. `open_container` on a group-box must be rejected once group hide/show semantics land.

**Files:**
- Modify: `editor/window.py` (`_draw_node`, `_redraw`, `_on_mouse_release`, `_on_node_resize`).

**Interfaces:**
- Consumes: `Canvas.group_members`, `Canvas.is_group_box`, `_render_canvas`, `_draw_node`, `_on_mouse_release`, `_on_node_resize`.
- Produces: group-box member rendering, drag clamp, drag out.

- [x] **Step 1: Write the failing tests.** (`test_group_box_draws_members` landed earlier as `test_group_box_renders_members`; `test_drag_inside_group_box_clamps` and frame-carry/rejection tests added 2026-11-07)

- [x] **Step 2: Run test to verify it fails.** (4 failed / 101 passed before implementation; 2 follow-up tests failed again before `8678a22`)

- [x] **Step 3: Implement drawing + clamping.** (`drag_group`, window routes, `_drag_group_member_with_clamp`, `open_container` rejection; review fix: membership beats the open-box branch)

- [x] **Step 4: Run tests to make them pass.** (105 → 107 green after review fixes)

- [x] **Step 5: Commit.** — `c110d29` + review-fix `8678a22`; ledger carries the clamp-only drag-out ruling pending a user decision before Task 4.

---

### Task 4: Context menus with Open in tab / Open container / Close / Take Out / Put / Close Container

> **From the 2026-11-07 group-exit decision:** the element menu must also carry
> **Leave Group** for members (`actions.leave_group`), because drag-out is
> clamp-only by ratified deviation 4 and `take_out` cannot exit a group.

**Files:**
- Modify: `editor/window.py` (`_handle_global_double_click` replaced by context menu callbacks, or new `_handle_element_context_menu`).

**Interfaces:**
- Consumes: `_open_box_tab`, `_open_container`, `_close_container`, `_take_out`, `_put`, `_close_group_box`.
- Produces: context menu wiring.

- [x] **Step 1: Write the failing tests.**

```python
# editor tests: context menu opens tab vs container
def test_element_context_menu_opens_in_tab(tmp_path): ...
def test_element_context_menu_opens_container(tmp_path): ...
```

- [x] **Step 2: Run test to verify it fails.**

- [x] **Step 3: Implement context menu callbacks.** (`_on_right_click` hit routing, `_element_menu_items`, `_show_element_menu`, group open/close/leave/ungroup wrappers)

- [x] **Step 4: Run tests to make them pass.** (114 passed)

- [x] **Step 5: Commit.** — `f02525a` `feat(editor): context menus with group open/close and leave group`

---

### Task 5: Container view (child_window + node_editor), no tabs in child windows

**Files:**
- Modify: `editor/window.py` (`_open_container`, `_close_container`, `_render_container`).

**Interfaces:**
- Consumes: `_render_canvas`, `Canvas.container_canvas`, `actions.open_container`, `actions.close_container`.
- Produces: `child_window` + `node_editor` container view; open/close.

- [x] **Step 1: Write the failing tests.**

```python
# hypergraph-easy-library/tests/unit/test_window.py
def test_open_container_creates_child_window_with_node_editor(tmp_path): ...
def test_close_container_removes_container_view(tmp_path): ...
```

- [x] **Step 2: Run test to verify it fails.**

- [x] **Step 3: Implement container open/close.** (`_open_container` child window + `_render_container` node editor; `_close_container` destroys view)

- [x] **Step 4: Run tests to make them pass.** (116 passed)

- [x] **Step 5: Commit.** — `d62a574` `feat(editor): container view as child window with node editor`

---

### Task 6: Virtual nodes (take-out / put)

**Files:**
- Modify: `editor/window.py` (virtual node create/destroy).

**Interfaces:**
- Consumes: `_take_out`, `_put`, `_render_canvas`, `_draw_node`.
- Produces: virtual node creation/destruction.

- [x] **Step 1: Write the failing tests.**

- [x] **Step 2: Run test to verify it fails.**

- [x] **Step 3: Implement.** (`_create_virtual_node`, `_destroy_virtual_node`, `_take_out`, `_put`)

- [x] **Step 4: Run tests to make them pass.** (119 passed)

- [x] **Step 5: Commit.** — `84bdad6` `feat(editor): virtual nodes bridge real elements across containers`

---

### Task 7: Full suite green and final verification

- [x] Run `./tasks.sh test` and confirm all green. (Final state of the arc: **122 passed**; the toolbar add-box group fix `4ebd947` was re-verified green, followed by the context-menu wiring, hand-made-box action and container-positioning fixes (final tree `864904f`).)

---

## Review checklist (for the executor)

- Context menu actions map correctly (open in tab vs open container).
- Group-box drag clamp + drag out semantics.
- Container view never creates tabs.
- Virtual nodes bridge real elements without moving them.

## Issues (later, post-plan)

- **Closing a box tab by double-click repositions an unrelated node.**
  Double-click on a box opens/closes its tab (OK); closing makes the tab's box
  become blue (closed) again. But closing causes *another* node to move under
  the box — to the box's position or the pointer's position. Possibly unrelated
  to the close itself.
  - **Status:** recorded for later; not fixed yet.
  - **Next step:** when this issue is taken up, ask the user to write the
    proper regression test describing the observed behaviour before fixing.
