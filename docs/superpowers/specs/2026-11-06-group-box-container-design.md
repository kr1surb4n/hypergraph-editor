# Group-Element & Container Architecture — Design

**Date:** 2026-11-06  
**Status:** draft — awaiting approval (Task 1–2 model/actions implemented 2026-11-06 under review 2026-11-07; deviations from this text are recorded in the plan's Task 2 section)  
**Repo:** `/home/kris/00___Castle/07__WorkShops/hypergraph`

---

## 1. Intent and why

The tab-first editor (committed at `42b3eb6`) shows each folder box in its own tab via a child canvas. That leaves two gaps:

1. There is no way to group arbitrary elements together on the same canvas and hide/show them as a single unit — a `group-box`.
2. Opening a box/folder always creates a tab; the user asked for opening inside a `child_window` hosting a `node_editor` (a "virtual canvas"), with virtual nodes bridging between the main canvas and the container.

This design keeps tabs (they remain the way to view a box's child canvas as a full canvas) but moves the **open-in-tab** action to the element context menu. Container views (`child_window` + `node_editor`) become the in-canvas opening mechanism. No tabs are created inside child windows.

The two co-existing ways of containing elements are:

- **group-box** — a `box` element on the real canvas whose open/close state hides/shows its contained elements and constrains drag motion to its borders. No `child_window` needed.
- **container view** — a `child_window` hosting a `node_editor` that renders a folder's contents as virtual elements, used when opening a box/folder that points at another location.

Relations between elements inside a container and elements outside it cross the boundary via **virtual nodes** (DPG nodes whose `user_data` points at the real element). The real element never leaves its canvas; the virtual node is the bridge.

---

## 2. Definitions

| Term | Meaning |
|------|---------|
| **Real canvas** | The DPG canvas element that is the main drawing surface of the viewport. All `box`, `folder`, `note`, `file` elements created via `Canvas.build`, `Canvas.add_note`, etc., are real canvas elements — direct children of the viewport canvas. |
| **Virtual canvas** | A `child_window` that hosts a `node_editor`. It is *not* a DPG canvas element itself; it is a view into elements that logically belong to a box/folder. Used for container views only. |
| **group-box** | A `box` element on the real canvas with `box.representation` set to `"open"`/`"closed"` and a `data.group_id` flag. It holds no child canvas. When closed it is a plain node. When open it visually contains its elements and constrains drag to its bounding rect. |
| **Virtual node** | A DPG node on the main canvas (or inside a virtual canvas) whose `user_data` references the ID of a real element elsewhere. It is the bridge for relations that cross container boundaries. |
| **Container view** | The `child_window` + `node_editor` shown when opening a box/folder that points at another location. Contains virtual elements representing the folder's contents. |

---

## 3. Goals, non-goals, anti-goals

### Goals
- A user can create a `group-box` element on the main canvas that groups existing real-canvas elements without moving them.
- Dragging an element into an open group-box constrains it to the group-box's borders; dragging out returns it to the main canvas.
- Closing a group-box hides its contents; reopening restores them.
- Opening a box/folder (one that points at another location) shows its contents inside a `child_window` hosting a `node_editor`.
- Relations between an element inside a container and one outside are represented by virtual nodes; the real element stays put.
- Context menus distinguish canvas background (add note) from element click (element actions: open/close/take/put).

### Non-goals (this iteration)
- No per-view box state persistence across restarts beyond what the model already supports.
- No DPG node editor nested inside a DPG node editor.
- No automatic save-on-every-resize debounce (existing behaviour).
- No CLI changes.

### Anti-goals (what would make this a failure)
- Elements inside a group-box being physically moved out of their canvas document.
- Relations being drawn as raw DPG links across separate `node_editor` instances (impossible by DPG's design).
- Opening a folder always creating a tab instead of a child_window view.

---

## 4. Constraints

1. DearPyGui 2.3.1 `node_editor` cannot be nested inside another `node_editor`.
2. DPG node links are scoped to a single `node_editor` instance; links across editors are impossible.
3. Elements live on the real canvas unless explicitly inside a container view.
4. The real-canvas `Canvas` document must remain the single source of truth for element identity and position.
5. `child_window` is the required container surface for container views (per user decision).
6. Group-boxes live strictly on the real canvas; they never create a `child_window` or a child canvas unless promoted to a folder.

---

## 5. Approaches considered

### A. Tabs only (current state)
Every box opens in a tab showing its child canvas.
- Trade-off: Cannot group arbitrary elements on the same canvas; opening a folder always hijacks a tab; no hide/show grouping.
- Ruled out: does not satisfy group-box or virtual-container requirements.

### B. child_window hosting a node_editor (virtual canvas) + group-box on real canvas
Container views open in a `child_window` with a `node_editor`. Group-boxes are `box` elements on the real canvas with hide/show and drag-constrain behaviour. Virtual nodes bridge cross-container relations.
- Trade-off: Requires new model fields (`data.group_id`, `box.group_mode`) and new DPG wiring (child_window → node_editor).
- Selected: satisfies all requirements, reuses the existing `_render_canvas` building block for container drawing.

### C. Plain node canvas inside group-box (no node_editor)
Nodes are DPG nodes dragged via existing mouse handlers; connections are virtual nodes/relations handled by `editor/actions.py`.
- Trade-off: Simpler DPG surface but requires re-implementing graph interactions we already have via virtual nodes.
- Ruled out for now: the virtual-node approach in B already covers relations; adding a second node canvas is redundant.

---

## 6. Model changes

### 6.1 `Element.box` / `Element.data` additions
New optional keys on a `box` element:
- `box["group_mode"]`: `"frame"` (default, normal box) or `"group"` (group-box hide/show mode).
- `data["group_id"]`: id of the group-box this element belongs to, when it is contained by a group-box on the real canvas.

New optional keys for container views:
- `box["canvas_id"]`: id of the child canvas this box points to (promoted box/folder). Already partially present via store sidecars; formalised here.
- `data["container_tag"]`: tag of the `child_window` hosting this box's container view, when open.

### 6.2 `Canvas` API additions
- `Canvas.group_members(group_box_id) -> list[Element]` — returns elements whose `data.group_id` == group_box_id.
- `Canvas.is_group_box(element_id) -> bool` — true if element is a box with `box.group_mode == "group"`.
- `Canvas.container_canvas(box_id) -> Canvas | None` — returns the child canvas a box/folder points to (reuses `_child_canvas`; public).

---

## 7. GUI changes

### 7.1 group-box on the real canvas
- Drawn as a normal node (themeable, resizable) when closed.
- When open:
  - Draws its member elements (found via `group_members`) visually inside its bounding rect.
  - Drag motion is clamped to the group-box's rect while the element is inside.
  - Dragging out snaps the element back to main-canvas coordinates and clears `data.group_id`.
- Closing the group-box hides its member elements; reopening restores visibility.
- The group-box never creates a `child_window` or child canvas.

### 7.2 container view (child_window + node_editor)
- Container views are **child windows** hosting a `node_editor`; they never contain tabs — no DPG `node_editor` is nested inside a child window, and no tab is created inside such a child window. Opening a container shows its contents as virtual elements inside the child window; closing the child window destroys the view; the original box node on the main canvas is restored to its closed (`▼`) form. Tabs remain for showing a box's child canvas as a full-canvas view, but they are now triggered only via the "Open in tab" context-menu action.
- Opening a box/folder that points at another location:
  1. Create a `child_window` near the box's position (or centered).
  2. Host a `node_editor` inside it.
  3. Render the target canvas's elements as nodes inside that editor (virtual elements).
  4. On the main canvas, show or keep the original box node labelled as open (`▼`).
- Closing the child_window destroys the container view; elements remain on their original canvas (no data loss).

### 7.3 virtual nodes (cross-container relations)
- `take-out`: create a virtual node on the main canvas whose `user_data` points at an element inside a container. This node can be linked to other main-canvas nodes.
- `put`: create a virtual node inside the target container view whose `user_data` points at a main-canvas element.
- Relations are stored as `relation` elements in the canvas document; virtual nodes are purely visual bridges.

### 7.4 Context menus
- Canvas background right-click → "Add Note" menu.
- Element right-click → element actions menu: Open in tab / Open container / Close / Take Out / Put / Close Container.

---

## 8. Build order (implementation steps)

1. Add model fields (`group_mode`, `group_id`, `canvas_id`) to `Element.box` / `Element.data`.
2. Add `Canvas.group_members`, `Canvas.is_group_box`, `Canvas.container_canvas`.
3. Extend `_draw_node` / `_redraw` to support `include_children=False` already done; add group-box member rendering.
4. Add drag clamping to group-box rect in `_on_mouse_release` / `_on_node_resize`.
5. Add group-box context menu (Open/Close/Take Out/Put).
6. Add `child_window` + `node_editor` container view for opening boxes/folders.
7. Add virtual-node create/destroy (`take-out`, `put`).
8. Tests: group-box hide/show, drag clamp, drag out, container view open/close, virtual node take/put.
9. Run `./tasks.sh test`; green before commit.

---

## 9. What's left to the builder

- Exact theme/styling for group-box border and interior.
- Exact positioning of the child_window (centered vs. near box).
- Whether virtual nodes are drawn as distinct visual nodes or as semi-transparent overlays.
- Keybindings for take-out/put (context menu is the minimum viable).

---

**Approval requested:** Reply with approval, corrections, or objections. Once approved, I will write the implementation plan (`writing-plans`) and then implement step by step with tests green at each step.
