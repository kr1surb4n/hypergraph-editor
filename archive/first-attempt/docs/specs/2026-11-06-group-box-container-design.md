# Group-Element & Container Architecture — Design

**Date:** 2026-11-06  
**Status:** **approved 2026-11-07** (user). Tasks 1–7 are implemented (model/actions `cfe8844`+`f4b0fda`, window fixes `f6a744a`/`c110d29`+`8678a22`, context menus `f02525a`, container views `d62a574`, virtual nodes `84bdad6`, final suite `864904f` (122 passed)); the three §10 deviations and the two §6 open decisions were ratified at approval time.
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

### 6.1 `Element.box` / `Element.data` additions (implemented, `cfe8844`/`f4b0fda`)
New optional keys on a `box` element:
- `box["group_mode"]`: `"frame"` (default, normal box) or `"group"` (group-box hide/show mode).
- `data["group_id"]`: id of the group-box this element belongs to, when it is contained by a group-box on the real canvas. The group-box element itself also carries its own id here (and in `box["group_id"]`), which is redundant with `element.id` but convenient for "am I in my own group?" checks; predicate code uses `data.group_id == element_id != group_box_id` style checks. **Decided 2026-11-07: keep the self-stamp.**

Membership truth: `group_members()` derives membership from `data.group_id`, so the group box's `members` list and the stamps must never diverge. `make_group_box()` enforces this: it validates every member lives on the same canvas up-front, and cleans the old group's `members` list when a member is stolen.

New optional keys for container views:
- `box["canvas_id"]`: id of the child canvas this box points to (promoted box/folder). Already partially present via store sidecars; formalised here.
- `data["container_tag"]`: tag of the `child_window` hosting this box's container view, when open. **Not yet used** — the GUI never sets it (Task 5).
- `data["bridges"]` (implemented, `f4b0fda`): list of `{"container": box_id, "direction": "out" | "in"}` entries. `take_out` records `direction="out"` (real element inside a container, virtual node appears outside it); `put` records `direction="in"` (real element on the main canvas, virtual node inside the container view). Entries are idempotent; the container argument is validated to resolve to a box with a child canvas. Task 6 renders one virtual node per entry.

### 6.2 `Canvas` API additions (implemented, `cfe8844`)
- `Canvas.group_members(group_box_id) -> list[Element]` — elements whose `data.group_id == group_box_id`; `[]` for unknown ids or non-group boxes. Excludes the group box itself.
- `Canvas.is_group_box(element_id) -> bool` — true if element is a box with `box.group_mode == "group"`.
- `Canvas.container_canvas(box_id) -> Canvas | None` — the child canvas a box/folder points to. **Quiet face (decided 2026-11-07, `11294c3`):** returns `None` for unknown ids, non-box elements, and hand-made/group boxes; the strict `child_canvas` remains internal. Siblings already returned `None`/`[]`.

Persistence: `Element.to_dict/from_dict` carries `data`/`box` wholesale and preserves unknown keys, so all of the above round-trip through the `.canvas/` sidecars with no store changes needed (verified).

---

## 7. GUI changes

### 7.1 group-box on the real canvas
- Drawn as a normal node (themeable, resizable) when closed.
- Creating (implemented, `4ebd947`): the toolbar **Add Box** groups the current multi-selection; DearPyGui multi-select uses **Ctrl+Click** (**Cmd+Click** on macOS), and fewer than two members is not a group.
- Labelling (implemented, `f6a744a`): `_draw_node` matches `group_mode == "group"` **before** the plain `free:` uri check (group uris are `free:<id>`, so order matters), and the label reads `group: <name> (N members)` — count, never raw member ids.
- When open:
  - Draws its member elements (found via `group_members`) visually inside its bounding rect.
  - **Drag-out (ratified 2026-11-07, deviation 4):** member drags are clamped absolutely — a clamp a drag can defeat is not a clamp, so dragging out does NOT clear `data.group_id`. Leaving a group is the explicit `actions.leave_group(canvas, element_id)` (unstamps one member, drops it from the group's `members`, keeps the group), reached from the Task 4 context menu. A member always keeps main-canvas
coordinates, so "snaps back to main-canvas coordinates" is trivially true.
  - Drag motion is clamped to the group-box's rect; membership beats open-box/bare drag behaviour in `_on_mouse_release`.
- **Dragging the frame (fixed in Task 3):** dragging a group-box now moves the frame and its members together via `actions.drag_group` (`_on_mouse_release` routes group-box drags there); members follow the frame.
- Closing the group-box hides its member elements; reopening restores visibility.
- The group-box never creates a `child_window` or child canvas; `open_container` on a group-box is rejected (Task 3 remainder, implemented).
- `ungroup_group()` (implemented, `f4b0fda`) dissolves only group-boxes (`is_group_box` guard) and clears each member's `data.group_id`; folder and hand-made boxes are untouchable.

### 7.2 container view (child_window + node_editor)
- Container views are **child windows** hosting a `node_editor`; they never contain tabs — no DPG `node_editor` is nested inside a child window, and no tab is created inside such a child window. Opening a container shows its contents as virtual elements inside the child window; closing the child window destroys the view; the original box node on the main canvas is restored to its closed (`▼`) form. Tabs remain for showing a box's child canvas as a full-canvas view, but they are now triggered only via the "Open in tab" context-menu action.
- Opening a box/folder that points at another location:
  1. Create a `child_window` near the box's position (implemented: positioned at the box, commit `814c147`).
  2. Host a `node_editor` inside it.
  3. Render the target canvas's elements as nodes inside that editor (virtual elements).
  4. On the main canvas, show or keep the original box node labelled as open (`▼`).
- Closing the child_window destroys the container view; elements remain on their original canvas (no data loss).

### 7.3 virtual nodes (cross-container relations)
- `take-out`: create a virtual node on the main canvas whose `user_data` points at an element inside a container. This node can be linked to other main-canvas nodes.
- `put`: create a virtual node inside the target container view whose `user_data` points at a main-canvas element.
- Relations are stored as `relation` elements in the canvas document; virtual nodes are purely visual bridges.
- Model state (implemented, `f4b0fda`): `actions.take_out(canvas, element_id, container_box_id)` and `actions.put(canvas, element_id, container_box_id)` record the bridge on the real element (`data["bridges"]`) and never move it. The two share one `_bridge` helper; direction distinguishes them (they are semantic opposites, not duplicates). Task 6 turns each entry into a real/virtual DPG node; the validation contract (`container_canvas` must resolve) is already enforced.

### 7.4 Context menus
- Canvas background right-click → "Add Note" menu.
- Element right-click → element actions menu: Open in tab / Open container / Close / Take Out / Put / Close Container. Delivered as the group-oriented context menu of Task 4 (`f02525a`): group boxes answer with Close Group / Ungroup / Open Group / Leave Group (the delivered forms of Close / Take Out / Put), plus Open in Tab / Open Container for folder boxes.

---

## 8. Build order (implementation steps)
1. ✅ Add model fields (`group_mode`, `group_id`, `canvas_id`) to `Element.box` / `Element.data`.
2. ✅ Add `Canvas.group_members`, `Canvas.is_group_box`, `Canvas.container_canvas`.
3. ✅ Extend `editor/actions.py` with `make_group_box` / `ungroup_group` / `take_out` / `put` / `open_container` / `close_container` with guards and directional bridges (`f4b0fda`).
4. ✅ `_draw_node` group-branch ordering and member-count labelling (`f6a744a`).
5. ✅ Group-box member rendering inside the frame; **members follow the dragged frame** (Task 3, `c110d29`).
6. ✅ Add drag clamping to group-box rect in `_on_mouse_release` / `_on_node_resize` (Task 3, `_drag_group_member_with_clamp`).
7. ✅ Add group-box context menu (Open/Close/Take Out/Put → Close Group / Ungroup / Open Group / Leave Group; Open in Tab / Open Container) (Task 4, `f02525a`).
8. ✅ Add `child_window` + `node_editor` container view for opening boxes/folders (Task 5, `d62a574`).
9. ✅ Add virtual-node create/destroy (`take-out`, `put` from `data["bridges"]`) (Task 6, `84bdad6`).
10. ✅ Run `./tasks.sh test`; green before commit (final: **122 passed**, final tree of the arc `864904f`).

---

## 9. Implementation status (2026-11-07)

| Piece | State | Evidence |
|-------|-------|----------|
| Canvas helpers (`is_group_box`, `group_members`, `container_canvas`) | done | `cfe8844`, 5 unit tests |
| Group actions with guards + directional bridges | done | `f4b0fda`, 7 unit tests |
| Window group label/data-node fix | done | `f6a744a`, 1 unit test |
| Bridge round-trip through the store | done | `data` carries through `to_dict/from_dict` (no model change needed) |
| Members follow dragged frame | done | Task 3, `c110d29` + review fix `8678a22`; `test_dragging_the_group_frame_carries_its_members` |
| Member drag clamping / clamp-only drag-out | done | Task 3, `_drag_group_member_with_clamp`; drag-out ruling (user, 2026-11-07) = clamp-only + explicit `leave_group` (spec deviation 4) |
| Context menus (close/open group, leave, open in tab / open container) | done | Task 4, `f02525a`; suite 114 |
| Container view (`child_window` + `node_editor`) | done | Task 5, `d62a574`; suite 116 |
| Virtual-node rendering from bridges | done | Task 6, `84bdad6`; suite 119 |
| Toolbar add-box creates a group-box | done (2026-11-07, review fix) | `fix(editor): toolbar add-box creates a group-box` (`4ebd947`), RED→GREEN test `test_add_box_creates_a_group_box_for_two_selected_notes` |

Suite: **122 passed** (`./tasks.sh test`, final tree of the group-element arc, `864904f`); every commit snapshot was re-verified green in isolation (90/99/100/100 across Tasks 1–2, then 105/107 Task 3, 114 Task 4, 116 Task 5, 119 Task 6, 120 Task 7).

---

## 10. Ratified deviations from the original text (2026-11-07)

Recorded after the second code review; these are deliberate, not drift:

1. `take_out` takes `(canvas, element_id, container_box_id)` — the original `(canvas, element_id)` could not say which container to bridge towards.
2. `close_container` closes by `box_id`, not by `container_tag` — box ids are the persisted identity; the GUI resolves its own window tag separately (`data["container_tag"]` remains available for it).
3. Bridges are `{"container", "direction"}` dicts, not a bare container-id list — take-out and put are semantic opposites and Task 6 needs the direction to place the virtual node.
4. Drag-out is **clamp-only**; leaving a group is the explicit `leave_group` action plus its context-menu item (user decision 2026-11-07, "Explicit leave action"). This supersedes §3's "dragging out returns it to the main canvas" and §7.1's original drag-out sentence — the second review showed the two could not coexist with an enforceable clamp, and `take_out` requires a real container so it cannot exit a group.

## 11. What's left to the builder

- Exact theme/styling for group-box border and interior.
- ~~Exact positioning of the child_window (centered vs. near box).~~ Resolved 2026-11-08: positioned at the box (`814c147`).
- Whether virtual nodes are drawn as distinct visual nodes or as semi-transparent overlays.
- Keybindings for take-out/put (context menu is the minimum viable).

---

**Approved 2026-11-07** (user): "1. keep the self-stamp 2. do the None. 3. approved." Implementation of Tasks 3–6 may proceed step by step with the suite green at each step.
