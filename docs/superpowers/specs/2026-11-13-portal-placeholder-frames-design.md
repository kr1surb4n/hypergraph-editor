# Portal Placeholder Frames (Canvas/Portal UI Slice) — Design

**Date:** 2026-11-13  
**Branch:** `secondary-main`  
**Status:** Approved (brainstorm, Sections 1–3) — UI placeholder slice, no navigation/proxy/mutability behavior

## 1. Goal

Make scaffolded portals **visible and interactive placeholders** on the drawlist canvas: render portal frames from persisted `portals[]` data, allow **select/move/resize**, and allow **creating** a portal placeholder from the UI, with changes **persisted** in the v3 `.canvas` envelope. This slice delivers a concrete, testable portal presence without navigation or data-projection behavior.

## 2. Scope & decisions

- **Chosen slice:** **(1) Visible portal placeholder/frame** with **(C) render + select/move/resize + create** (persisted).
- **Approach:** **A — Portal-as-`SceneCard` bridged for runtime interaction, persisted distinctly in `portals[]`.**
  - Runtime: each portal is a `SceneCard` in `Scene.cards` so existing hit-test, selection, drag, resize, and render paths apply.
  - Persistence: portal records live in **`portals[]`** only and are **never** serialized into **`cards[]`**.
- **Create UI:** right-click empty canvas → **“Add portal placeholder”** at click position.
- **Create defaults:**
  - `placement_id`: `portal:<uuid>` (stable, unique)
  - position: click world `x,y`
  - size: `200.0 × 140.0` (subject to existing min-size enforcement)
  - `label`: `"Portal"`
  - `kind`: `"portal"`
  - `portal.target`: stub placeholder ref (simple JSON-safe placeholder descriptor/id; no target picker)
  - `portal.mode`: `"open_in_place"` (metadata only)
  - `portal.mutability`: `"read_only_linked"` (placeholder, unenforced)
  - `portal.view_state`: `{}` (placeholder)
  - `portal.extensions`: `{}` (placeholder)
- **Display:** a **distinct** portal frame/card showing at least the **label** and simple read-only **target** and **mode** hints. No content projection.
- **Interaction:** **select/move/resize** using existing gesture/command flow; geometry/create changes committed via `Dispatcher` and persisted.
- **Constraints preserved:** filesystem remains read-only (only `.canvas` sidecar view state changes); DPG only at adapter edge; no `node_editor` APIs in `workspace_shell_dpg`; existing card/preview/image/note behavior unchanged.

### Out of scope

- Enter/open-in-place **navigation** or switching primary view; breadcrumbs.
- Actual open-in-place **content projection** beyond a static placeholder frame.
- Proxy/reference resolution or mirroring; proxy UI.
- Mutability enforcement, read/write gates, copy-on-write, or location-change policies.
- Cycle detection/guards, nested portal runtime behavior beyond safe data round-trip.
- Target picker/source selection UI.
- New portal-specific representations/registry entries (unless required only as an internal stable marker).

## 3. Architecture

1. **Runtime bridge:** represent each portal in `Scene` as a `SceneCard` marked `kind="portal"` with portal metadata, so selection, drag, resize, and hit-testing reuse current card mechanics.
2. **Persistence boundary:** on load, materialize `portals[]` envelope records into portal `SceneCard`s merged into the interactive scene; on save, collect durable portal scene cards and write them to **`portals[]`**, excluding them from **`cards[]`**. `proxies[]` and `canvas` continue to round-trip as before.
3. **Commands:** reuse `move_placement` and `resize_placement` for geometry; add a view-local reversible **`add_portal`** command for creation. All committed changes flow through `Dispatcher`/history (undo/redo consistent with existing reversible commands).
4. **UI:** canvas menu adds **“Add portal placeholder”**; adapter renders portal cards with a distinct frame and read-only label/target/mode hints; no navigation actions.

## 4. Data model & runtime/persistence mapping

### 4.1 Runtime: portal as `SceneCard`

- **Scene membership:** portal placeholders are stored in `Scene.cards` for interaction and rendering.
- **Identity/geometry:** `placement_id` (e.g. `portal:<uuid>`), `x`, `y`, `w`, `h`, `label`, `selected`, `ephemeral=False`.
- **Kind/marker:** `kind="portal"` (authoritative marker for portal handling/rendering/persistence split).
- **Portal metadata:** add optional **`portal: dict[str, Any] | None = None`** on `SceneCard` (JSON-safe), holding at least:
  - `target`: stub placeholder ref (JSON-safe)
  - `mode`: `"open_in_place"` | `"enter"` (metadata; create default `"open_in_place"`)
  - `mutability`: placeholder string (create default `"read_only_linked"`)
  - `view_state`: dict placeholder
  - `extensions`: dict placeholder
  - additional/unknown keys should be preserved where practical on round-trip.
- **Other fields:** `source_path=None`, `note_text=""` by default. `representation_id` may be set to a stable portal value or left default; rendering keys primarily off `kind=="portal"`.

### 4.2 Persistence mapping (v3 envelope)

- **Load (`portals[]` → scene cards):** for each portal record dict in `ShellCanvasData.portals` / document `portals[]`, materialize a `SceneCard`:
  - map `placement_id, x, y, w, h, label` (with safe defaults for missing/malformed geometry consistent with existing normalization style)
  - set `kind="portal"`, `ephemeral=False`, `source_path=None`
  - populate `card.portal` with normalized portal metadata (`target`, `mode`, `mutability`, `view_state`, `extensions`, preserving extra keys when feasible)
  - add to the interactive scene so it is renderable and hittable.
- **Save (portal scene cards → `portals[]`):** when writing the v3 document:
  - identify durable portal cards in `scene.cards` (e.g. `kind == "portal"` or portal metadata present)
  - serialize each to a plain dict record in **`portals[]`** containing geometry/identity/label plus portal metadata
  - **exclude** portal cards from **`cards[]`**; `cards[]` persists only normal durable cards/notes (existing behavior)
  - `proxies[]` and `canvas` serialization remain unchanged.
- **`durable_cards` / card list semantics:** portal cards are durable (not ephemeral) but must not be treated as ordinary `cards[]` entries; persistence logic must explicitly split portal vs non-portal durable cards.
- **Compatibility:** existing v1/v2/v3-without-portals documents continue to load/save as today; missing/empty `portals[]` yields no portal cards.

### 4.3 Folder merge survival

- `build_folder_scene` merges current folder listing with saved view state and must **preserve durable portal placeholder cards** (not file-backed folder entries) by stable `placement_id`.
- Portal cards must not be dropped because they lack a corresponding filesystem entry, and must not be duplicated. Merging must keep their geometry/label/portal metadata and non-ephemeral durability.

## 5. Rendering (adapter)

- **Branch:** render portal cards via a dedicated portal path when `kind == "portal"` (checked before/independent of preview/image/note content assumptions as appropriate).
- **Frame:** draw a **clearly distinct** card/frame style (different fill/border/accent from normal file/note cards) while preserving visible selection state when selected.
- **Content (read-only, clipped/wrapped):** inside the frame render at least:
  - `label` (e.g. `"Portal"`)
  - target hint derived from `portal.target` (short, human-readable placeholder string)
  - mode hint (e.g. `mode: open_in_place`)
- **No projection/navigation:** the frame is a placeholder object only; no target content is loaded or rendered.
- **Non-regression:** preview, image, note, and default label rendering for non-portal cards remain unchanged.

## 6. Commands, menu, and interaction

### 6.1 Create

- **Canvas menu:** extend `build_canvas_menu` / canvas actions to include **“Add portal placeholder”** (label as specified) alongside existing canvas actions.
- **Command:** `add_portal`
  - `scope=CommandScope.VIEW_LOCAL`, `reversible=True`
  - payload includes: `placement_id`, `x`, `y`, `w`, `h`, `label`, `kind="portal"`, `portal` (target/mode/mutability/view_state/extensions), `ephemeral=False`, `source_path=None` (and any required stable fields)
  - applied in `SceneState._apply_command`: validates required fields (unique id, finite geometry), normalizes/enforces min size, appends durable portal `SceneCard`
- **UI flow on commit:** persist sidecar, redraw, **select** the new portal card. No note editor popup.

### 6.2 Move and resize

- Reuse existing `move_placement` and `resize_placement` commands/gestures and `SceneState` handling for portal cards (geometry on `SceneCard`). Existing min-size and preview behavior apply.

### 6.3 Selection and context menu

- Portal cards are hittable/selectable and can be right-clicked like other cards.
- Context menu may be built with the existing registry; portal-specific destructive/navigation actions are **not** added. Harmless existing actions that degrade safely may remain; “Inspect” (if shown) should present read-only portal info (placement/kind/label/position/size and target/mode/mutability hints) without mutation.
- No “Represent as…” requirement for portals in this slice beyond not breaking existing behavior.

### 6.4 Dispatcher/persistence flow

- Committed create/move/resize dispatch through `Dispatcher`; on success the adapter persists and redraws (same pattern as existing committed changes). Undo/redo relies on existing reversible/history semantics.

## 7. Adapter/session state integration

- **Load/startup:** load `ShellCanvasData` (canvas/scene/cards-derived/portals/proxies). Materialize portal records into scene cards and ensure `initial_scene`/folder merge includes them. Keep `canvas_doc` available for save.
- **Persist:** `persist_now` must save portal data **derived from current scene portal cards** (not the stale initially loaded `state["portals"]` list) so creates/moves/resizes survive. Save envelope as `ShellCanvasData(canvas=canvas_doc, scene=scene, portals=<derived>, proxies=<current proxies>)`.
- **State consistency:** `state["portals"]` may be refreshed from derived portal records after successful persist/load as convenient, but correctness must not depend on stale copies.

## 8. Error handling & edge cases

- Ignore or safely skip malformed portal records that cannot produce a valid card/id/geometry, consistent with existing tolerant normalization where practical (no crash on load/save).
- Duplicate `placement_id` on create is rejected by command application (no half-created card).
- Degenerate/missing geometry normalized to safe defaults/min sizes consistent with existing card handling.
- Portal cards must never be written into `cards[]` and must never be treated as filesystem-backed entries.

## 9. Verification

`./tasks.sh test` must be green. Pure modules remain DPG-free; no `node_editor` in `workspace_shell_dpg`.

- **Persistence/mapping:** save writes portal scene cards to `portals[]` and excludes them from `cards[]`; load materializes `portals[]` into portal `SceneCard`s with geometry/label/portal metadata; v1/v2/v3-without-portals remain compatible; `proxies[]`/`canvas` still round-trip.
- **Folder merge:** durable portal cards survive `build_folder_scene` merge with current listing (not dropped, not duplicated) alongside virtual notes and file-backed cards.
- **Commands/interaction:** `add_portal` creates a portal with approved defaults at click position (view-local, reversible) and enforces min size/unique id; `move_placement` and `resize_placement` update portal geometry and commit via dispatcher.
- **Rendering (as testable):** portal cards identified by kind render through a distinct portal path showing label and target/mode hints (unit-testable via pure helpers/render-branch logic where feasible); non-portal rendering unchanged.
- **Menu:** canvas menu offers “Add portal placeholder” and builds/dispatches `add_portal`; existing menu behavior remains intact.
- **Regression/coupling:** existing scene/persistence/folder/representation/menu/adapter-related unit tests remain green; no `dearpygui` imports in pure modules; no `node_editor` usage.
- **Manual (optional):** DPG UI smoke to confirm distinct frame, hints, create/select/move/resize, and reload persistence.

## 10. Alignment

- Builds directly on Step 4/7 redesign scaffolding (`CanvasDocument`/portal/proxy records, v3 envelope, view-projection separation) without implementing navigation or projection execution.
- Reuses established card interaction and command/dispatcher patterns (consistent with notes/move/resize) while preserving the on-disk `cards[]` vs `portals[]` distinction required by the scaffold.