# Portal Open-in-Place Projection Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show a live, read-only view of a portal target folder canvas inside the portal frame with independent inner pan/zoom, toggled from the portal menu and persisted in portal view state.

**Architecture:** Add pure/DPG-free helpers for portal projection state, inner content geometry, and projected-scene eligibility/loading; store projection open/camera in `portal.view_state.projection` via a reversible view-local `set_portal_projection` command applied in `SceneState`. In the adapter, load/cache projected folder scenes, render projected cards clipped into the portal inner rect using a portal-local camera, and route wheel/drag over open projected content to inner zoom/pan while preserving portal resize/move/menu behavior elsewhere. No projected-item interaction, proxy/mirroring, mutability, or cycle guards.

**Tech Stack:** Python 3.13, `pathlib`/`os.path`, existing `workspace_core` Command/Dispatcher, `workspace_shell_dpg` scene/menu/persistence/navigation/folder_scene/camera/hittest/gestures/adapter, Dear PyGui drawlist rendering/events (adapter edge), pytest.

**Spec:** `docs/superpowers/specs/2026-11-16-portal-open-in-place-design.md`

## Global Constraints

- Slice 3 only: live read-only embedded projection with independent inner pan/zoom and persisted portal-local view state. **No** interaction with projected items (select/drag/resize/edit/context menus inside projection), no open-in-place editing, no proxy/reference resolution or mirroring, no mutability enforcement/gates/copy-on-write/location-change policies, no cycle detection/guards, no Enter behavior changes.
- Projection open state and camera persist in `portal.view_state.projection` (JSON-safe) with defaults `open=true`, `pan_x=0.0`, `pan_y=0.0`, `zoom=1.0` when opening/missing fields; preserve other portal fields/unknown keys. Prefer preserving camera on close/reopen.
- Target resolution uses current path-target semantics relative to current canvas folder; unset/no-path or non-directory target must not project and must show clear in-frame/status feedback.
- Projected view is read-only and live in intent: built from destination folder listing merged with its saved `.canvas` (`load_shell_canvas` + `build_folder_scene`); no writes to projected folder except never (filesystem read-only except current canvas `.canvas` saves for portal view state).
- DPG/dearpygui only at adapter edge (`adapter_dpg.py`); pure modules remain DPG-free. No `node_editor` APIs in `workspace_shell_dpg`.
- Route input by area: resize handle wins; open projection inner content routes wheel to inner zoom and left-drag to inner pan; frame/chrome/outside-content keeps normal portal select/move/menu. Right-click on portal still opens portal menu.
- Keep existing non-portal behavior and rendering unchanged.

## Review Focus

1. **Projection state correctness/persistence:** `view_state.projection` defaults/normalization, open/close toggle, inner camera updates persist and round-trip through save/load/folder-merge without dropping other portal keys or corrupting targets/mode/mutability/extensions.
2. **Target/load eligibility and graceful fallback:** unset/no-path, missing, or non-directory targets do not crash or project; closed placeholders remain unchanged; open-but-unavailable projection shows clear status instead of stale/wrong content.
3. **Input routing isolation:** inner wheel/drag affects only portal-local camera when pointer is in open content (not resize handle); portal move/resize/menu and main-canvas pan/zoom/selection remain correct outside content and for non-projected portals.
4. **Render containment:** projected cards/content are confined to the portal inner rect (clipping/intersection) and transformed by portal-local camera relative to portal screen bounds; non-portal and closed-portal rendering unchanged.
5. **Read-only/no side effects:** projected scenes are never mutated/persisted by this slice; only current canvas portal view state persists; no proxy/mirroring/mutability/cycle behavior introduced.

## File Structure

- Create: `hypergraph-easy-library/src/workspace_shell_dpg/portal_projection.py` — DPG-free helpers for projection state defaults/normalization, inner rect math, portal-local camera mapping, and projection eligibility/status.
- Create: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_portal_projection.py` — unit tests for projection helpers/state helpers.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/persistence.py` — ensure portal metadata normalization preserves nested `view_state`/projection data (if needed).
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py` — projection view_state round-trip.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/menu.py` — projection toggle intent/command helpers and portal menu item.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py` — `SceneState` command handling, projected scene load/cache, render projection with clipping, input routing (hit/gesture) for inner pan/zoom, menu intent handling, persistence of camera updates.
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_portal_target.py` or new command tests — `set_portal_projection` apply behavior (DPG-free).
- Modify (if needed): `hypergraph-easy-library/src/workspace_shell_dpg/scene.py` — only if small shared helpers needed (prefer `portal_projection.py`).
- Docs/state/log (final): `PROJECT_STATE.md`, `NEXT_STEPS.md`, `work_logs/YYYY-MM-DD_HH-MM_portal-open-in-place.md`.

## Plan Notes

- DPG drawlist in this environment does not expose `push_clip_rect/pop_clip_rect`; implement containment by intersecting projected element screen geometry with the portal inner rect and constraining text layout to that rect. If a reliable drawlist clip API is available at implementation time, prefer it but keep behavior equivalent.
- Treat projected content as read-only: render projected cards with the same visual logic where practical but without interactive affordances/commands; do not call dispatcher for projected-item mutations.
- Keep implementation incremental and verify with `./tasks.sh test` frequently; manual DPG smoke is required for final confidence but may be environment-limited.

---

### Task 1: Projection state helpers and normalization

**Files:**
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/portal_projection.py`
- Create: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_portal_projection.py`
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/persistence.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py`

**Interfaces (produces):**
- `portal_projection.py`:
  - `default_portal_projection(open: bool = True) -> dict[str, Any]` returning `{"open": bool, "pan_x": 0.0, "pan_y": 0.0, "zoom": 1.0}`.
  - `normalized_portal_projection(value: Any, *, default_open: bool = False) -> dict[str, Any]` that returns a safe dict with finite `pan_x/pan_y/zoom` (default zoom 1.0, clamped to a sensible min/max e.g. 0.2..5.0) and boolean-ish `open`; missing/invalid -> defaults (closed by default unless specified).
  - `get_portal_projection(card_or_portal: Any) -> dict[str, Any]` reading `portal.view_state.projection` defensively and normalizing.
  - `is_portal_projection_open(card_or_portal: Any) -> bool`.
  - `portal_inner_rect(card_x: float, card_y: float, card_w: float, card_h: float) -> tuple[float, float, float, float]` returning world-space inner content rect `(ix, iy, iw, ih)` inset from portal frame (leave room for border/header/hints; exact constants fixed in implementation, must keep positive/minimum size when portal large enough).
  - `resolve_projection_folder(canvas_folder: str | Path, portal: Any) -> Path | None` returning resolved target folder `Path` when portal has a string path target, else `None` (reuse `portal_target_path_value`/`resolve_portal_target_folder` semantics).

**Consumes:** existing portal metadata shape (`portal.view_state` may be missing/malformed), `workspace_shell_dpg.navigation` helpers, `pathlib.Path`.

- [ ] **Step 1: Write failing tests for projection normalization, accessors, and inner rect**
  - In `test_workspace_shell_dpg_portal_projection.py`, add tests covering: default projection values; normalization of missing/invalid/non-finite/zoom bounds; `get_portal_projection`/`is_portal_projection_open` for open, closed, missing view_state, malformed projection; `portal_inner_rect` returns inset rect inside card bounds and never negative size for normal portal sizes; `resolve_projection_folder` returns resolved path for path target and `None` for stub/missing.
- [ ] **Step 2: Run tests to verify they fail**
  - Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_portal_projection.py -v`
  - Expected: FAIL (module/functions missing).
- [ ] **Step 3: Implement `portal_projection.py` with minimal correct helpers**
  - Add plain-English comments per function and defensive handling for malformed inputs.
- [ ] **Step 4: Run projection helper tests to verify pass**
  - Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_portal_projection.py -v`
  - Expected: PASS.
- [ ] **Step 5: Add failing persistence test for projection view_state round-trip (if needed) and adjust normalization**
  - In `test_workspace_shell_dpg_persistence.py`, add `test_portal_projection_view_state_round_trips_through_save_load(tmp_path)` saving a portal card whose `portal.view_state` contains `projection` (`open`, `pan_x`, `pan_y`, `zoom`) and asserting it survives save/load in card and `loaded.portals[0]["portal"]["view_state"]`. Run targeted test; if it fails because normalization discards nested projection data, update `persistence._normalized_portal_metadata` to preserve/normalize `view_state` as a dict without dropping `projection`.
- [ ] **Step 6: Run persistence tests to verify pass**
  - Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py -v`
  - Expected: PASS.
- [ ] **Step 7: Commit**
  - `git add hypergraph-easy-library/src/workspace_shell_dpg/portal_projection.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_portal_projection.py hypergraph-easy-library/src/workspace_shell_dpg/persistence.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py`
  - `git commit -m "feat(shell): add portal projection state helpers"`

---

### Task 2: `set_portal_projection` command and SceneState apply

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/menu.py`
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py`
- Modify/Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_portal_target.py` (extend) or create `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_portal_projection_command.py`

**Interfaces (produces):**
- `set_portal_projection_command(placement_id: str, *, open: bool | None = None, pan_x: float | None = None, pan_y: float | None = None, zoom: float | None = None) -> Command` in `menu.py` with `name="set_portal_projection"`, `scope=CommandScope.VIEW_LOCAL`, `reversible=True`, payload containing `placement_id` and provided projection fields (or full projection dict; choose one consistent shape and document in tests).
- `SceneState._apply_command` handles `set_portal_projection`: validates portal card exists and is `kind=="portal"`, ensures `card.portal` and `portal["view_state"]` are dicts, merges/normalizes projection (defaulting open camera to 0,0,1 when opening from missing state; preserving existing camera on close unless fields explicitly provided), stores into `view_state.projection`, returns `True` on success / `False` on invalid payload or missing/non-portal card.

**Consumes:** `normalized_portal_projection`/defaults, `SceneCard.portal`, `Dispatcher`.

- [ ] **Step 1: Write failing DPG-free tests for projection command/apply behavior**
  - Cover: toggling open sets `view_state.projection.open` true with default camera when missing; closing sets open false and preserves camera; updating pan/zoom updates values and preserves open/other portal fields (target/mode/mutability/extensions/unknown keys); rejects unknown/missing placement, non-portal, malformed payload.
- [ ] **Step 2: Run tests to verify they fail**
  - Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit -v -k "set_portal_projection"`
  - Expected: FAIL.
- [ ] **Step 3: Implement command factory and `SceneState` handling**
  - Keep logic minimal, defensive, and commented. Normalize zoom/finite numbers consistently with helper.
- [ ] **Step 4: Run tests to verify pass**
  - Run targeted `-k "set_portal_projection"` then `./tasks.sh test` if quick enough.
  - Expected: PASS.
- [ ] **Step 5: Commit**
  - `git add` changed files and `git commit -m "feat(shell): add set portal projection command"`

---

### Task 3: Portal menu toggle for open/close projection

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/menu.py`
- Test: extend/create DPG-free menu test if straightforward (e.g. `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_menu.py`) or verify via existing command/menu patterns

**Interfaces (produces):**
- `toggle_portal_projection_command`/intent helper or menu item builder that emits the appropriate `set_portal_projection` command: label **“Open in place”** when `is_portal_projection_open` is false, **“Close projection”** when true.
- `build_context_menu` includes the projection toggle item for portal cards (placement present), ordered sensibly with Enter/Set target…/Inspect.

**Consumes:** `is_portal_projection_open`, `set_portal_projection_command`, portal detection.

- [ ] **Step 1: Write failing menu test(s) if feasible**
  - Assert portal context menu contains “Open in place” for closed portal and “Close projection” for open portal (using `SceneCard` target and `default_registry()`/existing menu build patterns). If no suitable test harness exists, skip to step 3 but keep change minimal and covered by command tests.
- [ ] **Step 2: Run to verify failure (if test added)**
- [ ] **Step 3: Implement menu toggle item and wire into portal actions**
- [ ] **Step 4: Run tests**
  - Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && ./tasks.sh test`
  - Expected: PASS.
- [ ] **Step 5: Commit**
  - `git commit -m "feat(shell): add open in place portal menu toggle"`

---

### Task 4: Projected scene loading and rendering in portal (read-only)

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/portal_projection.py` (add pure helpers as needed, e.g. rect intersection, projected screen transform helpers)
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py`
- Create/Modify tests: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_portal_projection.py`

**Interfaces (produces):**
- Pure helper(s) for: computing portal inner screen rect from card screen rect, intersecting screen rects, and mapping projected world coords to screen within a portal-local camera anchored to inner rect origin (so `projected_screen = inner_origin + projected_world * inner_zoom + inner_pan` in screen space, consistent and testable).
- Adapter logic to load projected folder scene for an open, eligible portal: resolve target folder from current canvas folder; if directory, `Scene` = `build_folder_scene(folder, load_shell_canvas(folder).scene)`; else unavailable with clear status. Cache in adapter state keyed by `placement_id` (and/or target path) to avoid redundant loads; clear/rebuild on open, target/folder changes, and when needed.
- `render`/portal render path: for open projection with available scene, draw clipped projected cards into inner rect (reuse card drawing primitives where possible but read-only; do not require projected interactivity). For open-but-unavailable, draw clear status text. Closed portals keep existing placeholder.

**Consumes:** `resolve_projection_folder`, `get_portal_projection`, `portal_inner_rect`, `load_shell_canvas`, `build_folder_scene`, existing draw helpers.

- [ ] **Step 1: Write failing tests for pure geometry/mapping helpers**
  - Test inner rect mapping and rect intersection/clamping helpers (screen-space containment math) with deterministic values.
- [ ] **Step 2: Run to verify failure**
- [ ] **Step 3: Implement helpers and adapter rendering/loading**
  - Keep DPG calls in adapter only. Contain projected drawing to inner rect by geometry intersection and constrained text layout. Do not mutate projected scenes or persist them. Ensure portal frame/chrome/selection still visible and non-portal rendering unchanged.
- [ ] **Step 4: Run tests**
  - Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && ./tasks.sh test`
  - Expected: PASS (UI visuals verified manually).
- [ ] **Step 5: Commit**
  - `git commit -m "feat(shell): render open portal projections"`

---

### Task 5: Input routing for inner pan/zoom and camera persistence

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py`
- Modify (if needed): `hypergraph-easy-library/src/workspace_shell_dpg/portal_projection.py`
- Test: pure helper tests in `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_portal_projection.py` (e.g. wheel zoom math, hit-in-inner-rect) as feasible

**Interfaces (produces):**
- Hit/routing helpers (pure if possible) to determine: pointer over portal resize handle, pointer in open portal inner content, which open portal is topmost for content interaction.
- Adapter behavior: wheel over open inner content zooms portal-local camera around cursor and does not change main camera; left-drag over open inner content pans portal-local camera (transient during drag, committed/persisted on end via `set_portal_projection` dispatch without breaking interaction smoothness); resize handle and non-content portal interactions behave as before; main-canvas interactions unchanged outside.

**Consumes:** `get_portal_projection`, `portal_inner_rect`, `set_portal_projection_command`, `hit_test_resize_handle`, screen/world conversion helpers, scene order (topmost wins).

- [ ] **Step 1: Write failing tests for pure routing/zoom helpers where practical**
  - E.g. inner-content hit detection given rects, zoom-around-point math producing expected pan/zoom.
- [ ] **Step 2: Run to verify failure**
- [ ] **Step 3: Implement input routing and camera commit in adapter**
  - Add state for active inner-pan gesture (placement id, start mouse, start pan). On wheel: if over open inner content, update/commit portal projection zoom/pan and redraw (consume so main wheel handler logic does not double-apply incorrectly). On mouse down/move/release: prefer resize handle; else if in open inner content start/update/end inner pan (persist on end); else fall back to existing select/drag/pan logic. Keep menu/right-click behavior for portal cards.
- [ ] **Step 4: Run tests**
  - Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && ./tasks.sh test`
  - Expected: PASS.
- [ ] **Step 5: Commit**
  - `git commit -m "feat(shell): route portal projection pan and zoom"`

---

### Task 6: Verification, docs/state alignment, and cleanup

**Files:**
- Modify: `PROJECT_STATE.md`, `NEXT_STEPS.md`
- Create: `work_logs/2026-11-16_HH-MM_portal-open-in-place.md`
- Modify (only if needed): `hypergraph-easy-library/src/workspace_shell_dpg/README.md`

**- [ ] Step 1: Run full verification and coupling checks**
  - Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && ./tasks.sh test` (expect PASS).
  - Run: `rg -n "import dearpygui|from dearpygui" hypergraph-easy-library/src/workspace_core hypergraph-easy-library/src/workspace_shell_dpg/scene.py hypergraph-easy-library/src/workspace_shell_dpg/persistence.py hypergraph-easy-library/src/workspace_shell_dpg/menu.py hypergraph-easy-library/src/workspace_shell_dpg/portal_projection.py hypergraph-easy-library/src/workspace_shell_dpg/navigation.py` (no matches).
  - Run: `rg -n "node_editor" hypergraph-easy-library/src/workspace_shell_dpg` (no matches).

**- [ ] Step 2: Manual DPG smoke (if available)**
  - Open in place on a portal with valid folder target: live contents visible inside frame, clipped; wheel zooms inside, drag pans inside; portal still movable/resizable; close/reopen restores/preserves state per spec; missing/unset target shows clear status; main canvas interactions unchanged.

**- [ ] Step 3: Update state/queue docs and work log**
  - Record Slice 3 complete (approach 1), commits/HEAD, test count, behavior summary, manual smoke status, and remaining deferred slices (4 proxy/mirroring, 5 mutability/copy-on-write, 6 cycle guards) plus other backlog items.

**- [ ] Step 4: Commit**
  - `git add PROJECT_STATE.md NEXT_STEPS.md work_logs/*portal-open-in-place*.md hypergraph-easy-library/src/workspace_shell_dpg/README.md` (README only if modified)
  - `git commit -m "docs: record portal open in place slice"`

## Execution Handoff

After saving and self-reviewing the plan, ask the user to review and choose an execution method (**Subagent-driven** or **Native**) before implementation, unless an execution method has already been supplied.
