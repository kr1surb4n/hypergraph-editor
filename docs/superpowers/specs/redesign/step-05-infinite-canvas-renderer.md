# Step 5 — Infinite Canvas Renderer (DearPyGUI, no `node_editor`)

**Goal:** render and interact with the workspace on a custom infinite canvas.

## 5.1 Rendering architecture

### Instructions
1. Create a renderer/shell boundary:
   - **core state/view model** produces what to draw (placements, representations, selection, portals, overlays);
   - **DPG adapter** draws using `drawlist`/draw nodes/layers and collects input.
2. Do not make DPG item tags the source of truth for domain state.
3. Use explicit redraw triggers from state events/command completion; coalesce high-frequency updates during gestures.
4. Plan layers/z-order: background/grid (optional), portal frames, objects, selection/handles, transient overlays/menus.

### Verification
- Domain state can be tested without DPG.
- Renderer can be replaced/ported later with minimal core changes.

## 5.2 World coordinates, pan, and zoom

### Instructions
1. Define a camera/view transform:
   - `world -> screen` and `screen -> world` conversions;
   - pan offset;
   - zoom scale (with min/max clamps).
2. Store object positions in world coordinates.
3. Handle input mapping:
   - mouse position via drawing mouse pos / local coords as appropriate;
   - wheel for zoom or pan (choose and document; make configurable later);
   - middle/right-drag or space-drag for pan (choose defaults carefully).
4. Ensure hit-testing uses transformed coordinates consistently.
5. Define behavior for high zoom levels and precision.

### Verification
- Objects stay under the cursor when zooming (if chosen) or behave predictably.
- Dragging/panning does not “lose shape”.

## 5.3 Hit-testing and selection

### Instructions
1. Implement hit-testing against rendered bounds/representation-provided shapes.
2. Respect z-order and portal boundaries (input inside portal goes to portal/projection context when appropriate).
3. Support selection states needed by commands:
   - single select,
   - multi-select (if retained),
   - box selection (optional later) — do not depend on `get_selected_nodes`.
4. Selection state lives in view/command context, not only in DPG widgets.

### Verification
- Right-click/drag/select work for objects, portals, and empty canvas.

## 5.4 Drag, resize, and gestures

### Instructions
1. Translate pointer gestures into commands:
   - gesture start captures target/hit;
   - move updates preview or local interaction state;
   - commit issues command(s) on release/cancel.
2. Use representation/action rules to interpret drags (move object, move proxy, create link, file operation intent, resize handle, pan canvas).
3. Implement resize handles where needed as representation/overlay affordances.
4. Avoid immediate persistence on every pixel; persist by policy after committed commands.

### Verification
- Undo/redo can treat a drag as one logical action where appropriate.

## 5.5 Text/widgets and rich interaction overlays

### Instructions
1. Drawlist primitives cannot host DPG input widgets. Plan hybrid overlays:
   - temporary `add_input_text`/widgets positioned in screen space for editing;
   - modal or side inspector for complex representations;
   - dedicated child windows only when justified.
2. Route widget edits back through commands/policies (read-only checks, data vs view state).
3. Keep focus management explicit (canvas vs text edit vs menu).

### Verification
- Note/text editing remains possible without `node_editor`.
- Read-only linked data cannot be edited through an overlay widget.

## 5.6 Portal rendering

### Instructions
1. Render portal frames as objects with local bounds in the parent canvas.
2. Render portal contents using the same representation/renderer pipeline against a projected view model and clipped/scrolled region as needed.
3. Make portal source, read-only/read-write state, and copy/enter actions visible.
4. Reuse command/policy checks for interactions inside the portal.

### Verification
- A portal feels like “a canvas object that contains a canvas view” without becoming a separate ad hoc UI system.

## 5.7 Checklist — Step 5 complete

- [ ] Renderer/shell boundary defined.
- [ ] World/screen transform and camera controls defined.
- [ ] Hit-testing/z-order/portal input routing defined.
- [ ] Selection model defined without `node_editor`.
- [ ] Gesture-to-command lifecycle defined.
- [ ] Widget overlay strategy for text/rich edits defined.
- [ ] Portal rendering strategy defined.
