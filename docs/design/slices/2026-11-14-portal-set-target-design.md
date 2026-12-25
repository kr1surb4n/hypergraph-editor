# Portal Slice 1 — Set/Pick Portal Target (Design)

**Date:** 2026-11-14  
**Branch:** `secondary-main`  
**Status:** Proposed (awaiting approval) — set/pick target only, no navigation/projection/resolution

## 1. Intent / why

Let users assign a real destination to a portal placeholder so later slices can open/navigate or project it. This slice adds a way to **set or pick a portal’s target folder path** (typed or browsed), stored and displayed clearly, without implementing navigation, open-in-place projection, proxy resolution, or mutability enforcement.

## 2. Goals

- Provide **“Set target…”** on a portal card’s right-click (context) menu.
- Open a dialog with a **path text field** (type/paste) and a **Browse** button (folder-picker dialog); confirm applies, cancel discards.
- Store the target as a **path relative to the current canvas folder**. Typed paths are treated as relative; a browsed absolute path is converted to relative to the current folder (including `..` paths). **Any path is allowed**, even if it does not exist yet.
- Update portal metadata, show the target path in portal hints and Inspect, and persist via existing command/dispatcher/save flow.
- Keep filesystem read-only except normal `.canvas` view-state saves; no `node_editor` APIs in `workspace_shell_dpg`; DPG only at adapter edge.

## 3. Non-goals / out of scope

- No enter/navigate, open-in-place projection, breadcrumbs, proxy/reference resolution or mirroring.
- No mutability enforcement/gates UI, copy-on-write, or location-change policies.
- No cycle detection/guards.
- No path existence/permission validation or target resolution in this slice.
- No changes to portal creation defaults except as needed to remain compatible with target display/normalization.

## 4. Approach (chosen)

**Single sensible approach (approved):** context-menu action → modal dialog (text + Browse) → reversible view-local command → `SceneState` apply → persist/redraw.

## 5. Design

### 5.1 Target data shape

- Represent a set target in `portal.target` as a JSON-safe object, e.g. `{"path": "<relative_path>", "kind": "folder_canvas"}`.
- Preserve other portal fields (`mode`, `mutability`, `view_state`, `extensions`, and unknown keys) when updating the target.
- **Unset/clear:** an empty/whitespace-only path on confirm clears the target back to the stub placeholder (e.g. `{"canvas_id": "stub", "kind": "placeholder"}`) so “no target” remains explicit.
- Persistence continues to store portal metadata in `portals[]` (scene-derived), round-tripping the updated target shape; existing normalization must tolerate/normalize both stub and path targets safely.

### 5.2 UI flow (adapter, DPG edge)

- **Menu:** for portal cards, include a **“Set target…”** context-menu action (intent/action leading to the dialog; not a blind state mutation without the dialog input).
- **Dialog:** modal window with
  - a text input prefilled with the current target path (empty if stub/unset),
  - a **Browse** button that opens a DPG directory/folder picker,
  - **OK/Apply** and **Cancel** buttons.
- **Browse:** on folder selection, convert the chosen absolute path to a path relative to the current canvas folder (`state["folder"]`) and populate the text field (e.g. via `os.path.relpath`; allow `..`). Do not require the result to exist beyond what the picker returns.
- **Confirm:** read the (possibly edited) text field; treat it as a relative path (trimmed). If empty, clear target to stub; otherwise set `portal.target` path to the entered value as-is (relative). Dispatch the set-target command; on success persist/redraw.
- **Cancel:** close without changes.

### 5.3 Command & state

- Add a reversible, view-local command, e.g. **`set_portal_target`**, with payload identifying the portal `placement_id` and the new target value/path (exact payload shape fixed in plan, consistent with `SceneState` apply).
- `SceneState._apply_command` handles `set_portal_target`: locate the portal card, validate payload, update `card.portal["target"]` (and ensure `card.portal` dict exists) while preserving other portal fields; return handled/success appropriately. Reject unknown/malformed cases without crashing.

### 5.4 Display

- **Portal frame hints (`portal_hint_lines` / render):** when target has a `path`, show it clearly (e.g. `Target: <path>` or `→ <path>`); when stub/unset, show a clear placeholder (e.g. “No target”/stub).
- **Inspect:** show the target path when set (and mode/mutability as today), or a clear unset/stub indication.

### 5.5 Edge cases

- Browsed/typed paths may include `..` or point to non-existent folders — allowed and stored/displayed.
- Missing/malformed existing portal metadata must still normalize safely (as today).
- No filesystem reads/writes outside existing `.canvas` persistence.

## 6. Verification

- `./tasks.sh test` green.
- Unit tests as feasible (pure/DPG-free): target normalization/serialization round-trip for path targets and stub/cleared targets; command apply updates target and preserves other portal fields; hint/Inspect text shows path vs stub (where testable without live DPG). Adapter dialog/DPG picker is UI-edge (manual smoke if environment permits).
- Coupling: no `dearpygui` in pure modules; no `node_editor` in `workspace_shell_dpg`.
- Manual DPG smoke (if available): Set target via type/paste and via Browse, confirm/cancel, relative/`..`/non-existent paths, persistence across reload, hints/Inspect updated.

## 7. Alignment

- Builds on portal placeholder scaffolding/frames (`portal` metadata on `SceneCard`, `portals[]` persistence, existing render/inspect/menu/dispatcher patterns).
- Prepares Slice 2 (enter/navigate) by making targets meaningful without implementing resolution/navigation.

## 8. What’s left to the builder

- Finalize command name/payload and target object shape consistently across menu/action, state apply, persistence, hints, and tests.
- Implement DPG dialog + folder-picker wiring and relative-path conversion details in the adapter.
- Minor copy/label choices (e.g. “No target”) kept clear and consistent.