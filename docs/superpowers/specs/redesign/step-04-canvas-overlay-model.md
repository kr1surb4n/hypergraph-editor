# Step 4 — Canvas, Portal, and Virtual-Canvas Overlay Model

**Goal:** support entering canvases and opening canvases in place with safe, explicit data/link behavior.

## 4.1 Canvas document model

### Instructions
1. Define a **CanvasDocument** (or equivalent aggregate) containing:
   - canvas identity/source;
   - placements/objects/proxies present in this canvas;
   - local layout/presentation defaults;
   - view/navigation metadata (entered view state, breadcrumbs support data);
   - extension/settings namespace.
2. Separate **canvas source** (real/home canvas, possibly file-backed) from **canvas view/projection** used by a portal.
3. Define how a file/folder maps to a canvas source in the filesystem-backed case, without hardwiring every object to a file.

### Verification
- The model can represent the main entered canvas and multiple opened portals.
- A canvas can contain local objects, proxies, and portals.

## 4.2 Enter vs open in place

### Instructions
1. **Enter/navigate**: changes the primary view to a target canvas (file-manager-like). Maintain navigation history/breadcrumb data.
2. **Open in place (portal)**: creates a local portal object/frame on the current canvas that shows a target canvas projection.
3. Both actions must be available where appropriate; defaults can be configured (initial default: enter main canvas/start view as agreed).
4. Define focus/selection rules when interacting inside a portal vs the parent canvas.

### Verification
- “Look inside” and “open in place” are represented as explicit actions/representations, not ambiguous state.

## 4.3 Virtual-canvas overlay rules (projection)

### Instructions
Implement the agreed overlay/projection semantics as contracts/policies:
1. **Local to current canvas:** overlay position, size/frame presentation, internal view state.
2. **Objects inside overlay have local:** position, representation, presentation (view state).
3. **Linked/read-only by default:** underlying data/values reference the original/source.
4. **Enable read-write:** explicit command/policy gate allows data/value changes to propagate according to rules.
5. **Source location read-only:** the virtual-canvas’s reference to its source is not casually mutable.
6. **Object location changes:** only after explicit enablement and/or special commands, with clear semantics (move in source, move proxy, relink, etc.).
7. **Real copy:** explicit command creates an independent, fully editable copy on the main/current canvas; provenance is recorded.

### Verification
- A user can rearrange a portal view without mutating shared source data.
- Editing shared data requires an explicit, visible state transition or command.

## 4.3a Local grouping virtual-canvas (simple, non-projection)

### Instructions
Support the simpler legacy/useful grouping case as an explicit local construct:
1. **Local-only:** no source reference, no real filesystem file/folder/object backing required.
2. **Purpose:** group objects on the main/current canvas.
3. **Visual behavior:** grouped objects can be hidden visually when the group is collapsed/active as defined; hiding is view state, not deletion and not a filesystem move.
4. **Identity/structure:** the group is a workspace object with its own id/presentation/representation; membership is explicit structure.
5. **Do not confuse** with projection overlays (which link to source data) or with filesystem-backed folders.

### Verification
- Grouping hides/shows objects visually without moving files.
- Local grouping works without any external source canvas/file.

## 4.4 Proxy/reference placement

### Instructions
1. Define how an element from a portal/source canvas is “used” on the main canvas:
   - create a proxy/reference placement;
   - retain target identity;
   - allow local presentation/representation;
   - resolve data through source/projection rules.
2. Define broken proxy behavior (target missing, access denied, source changed). **Carry-over:** unresolved portals/proxies should keep last known useful view/metadata when safe and be marked unresolved; they must **never delete** source/target data.
3. Define deduplication/display rules (same source used multiple times) — allowed, with distinct placements unless intentionally shared.

### Verification
- Cross-canvas use is first-class and does not require graph-edge drawing.
- Unresolved references degrade safely without data loss.

## 4.5 Nested portals and cycles

### Instructions
1. Specify behavior for portal-inside-portal (nested overlays).
2. Prevent infinite recursion/cycles by:
   - detection rules,
   - depth limits or cycle markers,
   - safe placeholder rendering/command errors.
3. Keep navigation/enter behavior safe when cycles exist.

### Verification
- Cycles cannot crash the renderer or command system.

## 4.6 Checklist — Step 4 complete

- [ ] Canvas source vs view/projection defined.
- [ ] Enter and open-in-place actions defined.
- [ ] Virtual-canvas overlay local/shared fields defined.
- [ ] Read-only/read-write/copy/location policies defined.
- [ ] Proxy/reference placement defined.
- [ ] Broken target and deduplication behavior defined.
- [ ] Nested portal/cycle handling defined.
