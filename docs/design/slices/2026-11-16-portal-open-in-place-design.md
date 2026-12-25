# Portal Slice 3 — Open-in-Place Projection (Design)

**Date:** 2026-11-16  
**Branch:** `secondary-main`  
**Status:** Proposed (awaiting approval) — live read-only embedded projection with independent inner pan/zoom

## 1. Intent / why

Let users see and inspect a portal’s destination folder canvas **inside the portal frame** without leaving the current canvas. This slice adds an “open in place” projection: a live, read-only view of the target folder canvas rendered within the portal, with its own pan/zoom, so users can look around the destination while keeping their place.

## 2. Goals

- Add a way to **open and close** an in-place projection for a portal card from its context menu (toggle: “Open in place” / “Close projection”).
- When open, show a **live view** of the target folder’s canvas (folder listing merged with its saved `.canvas` view state) inside the portal’s content area.
- Support **independent inner pan/zoom** (portal-local camera) separate from the main canvas camera.
- Persist projection open state and inner camera in `portal.view_state` via the existing command/dispatcher/save flow.
- Keep projected content **read-only** in this slice; filesystem remains read-only except normal `.canvas` view-state saves. DPG only at adapter edge; no `node_editor` APIs in `workspace_shell_dpg`.

## 3. Non-goals / out of scope

- No interaction with projected items (no selecting, dragging, resizing, editing, or context menus inside the projected canvas).
- No open-in-place editing, proxy/reference resolution or mirroring, mutability enforcement/gates, copy-on-write, or location-change policies.
- No cycle detection/guards for nested/self-referential portals (deferred; missing/unloadable targets handled gracefully).
- No Enter/navigation behavior changes (Enter remains the primary-view switch).
- No per-item live refresh beyond what is practical in this slice; projection loads the target canvas when opened/activated and may be refreshed on redraw as feasible (builder to keep reasonable).

## 4. Approach (chosen)

**Approach 1 (approved by user): Interactive embedded projection inside the portal**
- Render target canvas cards into the portal’s inner area, clipped to the frame, using a portal-local camera stored in `portal.view_state`.
- Pointer/scroll over the portal content pans/zooms the inner camera; the portal frame can still be selected/moved/resized on the main canvas.
- Projected content is live/read-only. Inner selection/drag/edit of projected items is out of scope.

## 5. Design

### 5.1 Projection state and view_state

- Store projection state under `portal.view_state` (JSON-safe, preserved with other portal fields), e.g.:
  - `view_state.projection = {"open": bool, "pan_x": float, "pan_y": float, "zoom": float}`
- Defaults when opening or when fields are missing: `open=true`, `pan_x=0.0`, `pan_y=0.0`, `zoom=1.0`.
- Closing sets `open=false` while retaining camera values (so reopening restores view) unless builder chooses a simpler reset (either acceptable if consistent and tested; preserving is preferred).
- Existing portal metadata normalization/persistence must preserve `view_state.projection` (and unknown keys) without loss.

### 5.2 Menu and commands

- **Context menu (portal cards):** add a toggle action:
  - “Open in place” when projection is closed/unset.
  - “Close projection” when projection is open.
- **Command:** add a reversible, view-local command, e.g. **`set_portal_projection`**, payload identifying `placement_id` and the projection update (open/close and/or camera). Applied in `SceneState._apply_command` by updating `card.portal.view_state` (ensuring dicts exist) while preserving other portal fields/keys. On success persist/redraw.
- **Inner camera updates (pan/zoom):** committed as view-local state changes (same command shape or a focused variant) so they persist like other view changes; transient gesture previews should not corrupt committed state. Exact commit timing (on gesture end / throttled) left to builder, but final camera must persist.

### 5.3 Target loading and “live view”

- Resolve the portal target path relative to the **current canvas folder** (same path-target semantics as Slice 1/2). A portal with no path target or a target that is not a directory cannot be projected; show a clear in-frame/message indication and keep it closed/non-projecting.
- Build the projected scene using the same folder+saved-canvas merge as normal views (`load_shell_canvas` + `build_folder_scene`) so it reflects the destination folder’s current listing and its persisted view state.
- Projection is **read-only**: no edits to the projected folder’s `.canvas` or files are made by this slice. The adapter may cache loaded projected scenes per open portal for rendering; cache invalidation/refresh strategy is a builder detail but must avoid obviously stale behavior within a session where practical.

### 5.4 Rendering

- In the portal render branch, if projection is open and a projected scene is available:
  - define an **inner content rect** inside the portal frame (inset from frame/border and leaving room for label/hints/header as appropriate, or overlaying consistently) so content is visually contained.
  - **clip** drawing to the inner rect (DPG drawlist clip) and render projected cards using a camera transform derived from the portal’s screen rect plus the portal-local `pan_x/pan_y/zoom`.
  - draw a clear frame/chrome indicating it is an open projection (distinct from placeholder) while keeping portal selection visible.
- If projection is open but target is unset/missing/unloadable, render a clear in-frame status (e.g. “No target”, “Target folder not found”) instead of projected content.
- If projection is closed, keep the existing placeholder/hints rendering behavior.
- Non-portal cards and existing rendering behavior remain unchanged.

### 5.5 Interaction and input routing

- **Hit priority:** portal **resize handle** (bottom-right, screen-pixel area) keeps its existing behavior and wins over inner-content interactions.
- **When projection is open:** pointer events over the portal’s inner content area route to the **projected view**:
  - **Mouse wheel:** zoom the portal-local camera around the cursor (anchored zoom), independent of main canvas.
  - **Left-drag:** pan the portal-local camera (projected items are not selectable/draggable in this slice).
- **When projection is closed, or pointer over portal frame/chrome outside inner content (and not on resize handle):** existing portal interactions apply (select, drag/move portal, context menu as today).
- **Context menu:** right-click on a portal still opens the portal’s card menu (including Open/Close projection, Set target…, Inspect) regardless of projection state; projected items do not get their own menus.
- Main-canvas pan/zoom/selection behavior outside the portal is unchanged.

### 5.6 Edge cases and safety

- Missing/malformed `view_state`/projection fields normalize to safe defaults without crashing.
- Non-directory or empty targets do not project; user gets clear feedback.
- Projection state persists and round-trips through save/load and folder merges like other portal metadata.
- No filesystem writes outside `.canvas`; no projected-item mutation paths.

## 6. Verification

- `./tasks.sh test` green.
- Unit tests as feasible (DPG-free): projection state normalization/defaults and persistence round-trip in `view_state`; command apply toggles/updates projection and preserves other portal fields; target resolution/load eligibility for projection; any pure helpers for inner-rect/camera mapping or render-model preparation.
- Adapter/DPG behaviors (clipping, wheel/drag routing, live rendering) covered by manual smoke if environment permits; keep pure logic separated for testability where practical.
- Coupling: no `dearpygui` in pure modules; no `node_editor` in `workspace_shell_dpg`.

## 7. Alignment

- Builds on portal scaffolding/frames and target-setting (Slices 0–2): uses `portal.target` path, `portal.view_state`, existing scene/card rendering and command/dispatcher/persistence patterns.
- Aligns with redesign “open in place” as a local portal projection with local view state; defers proxy/mirroring, mutability/copy-on-write, and cycle guards to later slices.

## 8. What’s left to the builder

- Finalize command name/payload(s), exact `view_state.projection` schema defaults, and open/close label/copy.
- Define precise inner content rect/insets and draw order (clip boundaries, chrome, hints).
- Implement projected-scene loading/caching/refresh strategy and input-routing details consistent with existing gestures/hit-testing.
- Add/adjust tests for the chosen pure seams and update docs/state/log on completion.
