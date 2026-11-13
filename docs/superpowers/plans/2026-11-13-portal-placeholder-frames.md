# Portal Placeholder Frames Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add visible, interactive portal placeholder frames on the drawlist canvas (render, select/move/resize, create) persisted as v3 `portals[]` records without navigation, proxy resolution, or mutability enforcement.

**Architecture:** (Approach A) Bridge each portal as a `SceneCard` (`kind="portal"`, `portal` metadata dict) in `Scene.cards` so existing hit-test/gesture/render/command paths apply, while mapping `portals[]` ↔ portal scene cards at load/save boundaries so portals are stored only in `portals[]` (never `cards[]`). Add a view-local reversible `add_portal` command, canvas-menu create action, distinct portal rendering/hints, and scene-derived portal persistence in the adapter.

**Tech Stack:** Python 3.13, dataclasses, pytest, existing `workspace_core` command/dispatcher/history, DPG drawlist adapter (`workspace_shell_dpg`), v3 `.canvas/shell_canvas.json` sidecar.

**Spec:** `docs/superpowers/specs/2026-11-13-portal-placeholder-frames-design.md`

## Global Constraints

- Filesystem remains read-only in this slice; never write/modify opened folder contents. Only `.canvas` sidecar view state may change (create/move/resize/select persistence of portal/card state as specified).
- DPG/dearpygui usage only at the adapter edge (`adapter_dpg.py`); pure modules/helpers (`scene.py`, `persistence.py`, `folder_scene.py`, `menu.py`, `canvas_state.py`, `workspace_core`) must not import `dearpygui`. No `node_editor` APIs in `workspace_shell_dpg`.
- Portals are runtime-interactive `SceneCard`s but are persisted **only** in v3 `portals[]` and **never** in `cards[]`. `cards[]` remains normal durable cards/notes only. `canvas` and `proxies[]` continue to round-trip unchanged.
- Create defaults (canvas menu “Add portal placeholder”, click position): `placement_id="portal:<uuid>"`, `w=200.0`, `h=140.0`, `label="Portal"`, `kind="portal"`, `portal={"target": <stub JSON-safe ref>, "mode": "open_in_place", "mutability": "read_only_linked", "view_state": {}, "extensions": {}}`.
- Distinct placeholder frame shows at least label and read-only target/mode hints; no content projection, no navigation/enter, no proxy resolution/mirroring, no mutability enforcement/gates/copy-on-write, no cycle guards, no target picker.
- Committed create/move/resize go through `Dispatcher` (`CommandScope.VIEW_LOCAL`, reversible for `add_portal`/move/resize as applicable) and persist/redraw on success; reuse `move_placement`/`resize_placement` for portal geometry.
- Style: plain-English comment above every function and above non-obvious logical steps; keep accurate. Conventional commits. Run `./tasks.sh test` before finishing/commits as specified.

## Review Focus

1. **Portal/card persistence split:** durable portal scene cards must serialize to `portals[]` only and never appear in `cards[]`, while normal cards/notes still round-trip in `cards[]` and `canvas`/`proxies[]` remain unchanged. (Tested in Task 2.)
2. **Folder merge survival & non-file-backed identity:** portal cards (not file-backed, not filesystem-listed) must survive `build_folder_scene` merge/reload without being dropped or duplicated and must not be treated as folder entries. (Tested in Tasks 1 & 2.)
3. **Scene-derived persist, not stale loaded portals:** `persist_now`/save must write portals derived from current scene portal cards so create/move/resize survive, not the initially loaded `state["portals"]`. (Tested in Task 3 integration-style unit coverage and Task 5 verification.)
4. **Create command validation & defaults:** `add_portal` must reject duplicate/missing id and malformed/non-finite geometry, enforce min size, and create a durable portal card with approved defaults/metadata (view-local, reversible) at click coords. (Tested in Tasks 3 & 4.)
5. **Rendering branch isolation & distinct hints:** portal cards render via a distinct path showing label + target/mode hints (clipped/wrapped) with selection styling and without breaking preview/image/note/default rendering for non-portal cards. (Tested in Task 4.)

## File Structure

- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/scene.py` — add optional `portal` metadata on `SceneCard`; keep helpers compatible.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/folder_scene.py` — copy `portal` when cloning cards; preserve durable non-file-backed portal cards across merge (no drop/dup).
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/persistence.py` — map `portals[]` records ↔ portal `SceneCard`s on load/save; split portal cards out of `cards[]`; keep `proxies[]`/`canvas` round-trip and v1/v2 normalization.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/menu.py` — add `add_portal_command(...)` and include “Add portal placeholder” in `build_canvas_menu(...)`.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py` — `SceneState` handles `add_portal`; canvas menu/create flow selects new portal (no editor); render distinct portal frame with label/target/mode hints; inspect shows portal info; `persist_now` saves scene-derived portals.
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py` (portal field/defaults/preservation behavior)
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_folder_scene.py` (portal survives merge)
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py` (portals[] mapping/split/round-trip)
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_commands.py` and/or `test_workspace_shell_dpg_menu.py` (add_portal command/menu/dispatch)
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_render.py` or `test_workspace_shell_dpg_adapter_dpg.py` as appropriate for pure render-branch/helper coverage (portal branch distinct, hints) — inspect existing test patterns and choose the smallest fitting location; avoid requiring a live DPG GUI.
- Docs/state/log (Task 5): `PROJECT_STATE.md`, `NEXT_STEPS.md`, `work_logs/YYYY-MM-DD_HH-MM_portal-placeholder-frames.md`, optionally `hypergraph-easy-library/src/workspace_shell_dpg/README.md` if needed.

---

### Task 1: SceneCard portal metadata and folder-merge preservation

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/scene.py`
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/folder_scene.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_folder_scene.py`

**Interfaces (produces):**
- `SceneCard` gains optional `portal: dict | None = None` (JSON-safe portal metadata record) in `scene.py` with default `None`; existing cards unaffected.
- `folder_scene._copy_card(card: SceneCard) -> SceneCard` copies `portal` (and all existing fields) without mutation.
- `build_folder_scene(folder, saved=None, include_hidden=False) -> Scene` preserves durable non-file-backed, non-ephemeral portal cards (`kind=="portal"`, `placement_id` like `portal:*`, no `source_path`) across merges (not dropped, not duplicated) alongside virtual notes.

- [ ] **Step 1: Write failing tests (scene portal field)**

In `test_workspace_shell_dpg_scene.py` add tests:
- `test_scene_card_defaults_portal_metadata_to_none()` asserting `SceneCard(...).portal is None`.
- `test_scene_card_keeps_portal_metadata_dict()` creating a portal card `SceneCard("portal:p1", 10, 20, 200, 140, label="Portal", kind="portal", portal={"target": {"canvas_id": "stub"}, "mode": "open_in_place", "mutability": "read_only_linked", "view_state": {}, "extensions": {}}, source_path=None)` and asserting fields/metadata preserved and `ephemeral is False` by default.

- [ ] **Step 2: Run to verify failure**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py -v -k "portal"`  
Expected: FAIL (no `portal` field/behavior yet).

- [ ] **Step 3: Write failing tests (folder merge preserves portals)**

In `test_workspace_shell_dpg_folder_scene.py` add:
- `test_build_folder_scene_preserves_durable_portal_cards(tmp_path)` saving a `Scene` with one file-backed entry saved state, one virtual note, and one portal card `SceneCard("portal:u1", 30, 40, 200, 140, label="Portal", kind="portal", portal={"target":{"id":"stub"},"mode":"open_in_place","mutability":"read_only_linked","view_state":{},"extensions":{}}, source_path=None, ephemeral=False)`; build against a folder containing the matching file and assert portal card present with same id/geometry/label/kind/portal metadata, not duplicated, alongside note and listed file card.
- `test_build_folder_scene_does_not_treat_portal_as_file_backed(tmp_path)` ensuring a portal `portal:*` id without `fs:` and no `source_path` is kept even when no filesystem entry matches.

- [ ] **Step 4: Run to verify failure**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_folder_scene.py -v -k "portal"`  
Expected: FAIL (portal dropped or not copied/preserved as required).

- [ ] **Step 5: Implement minimal code**

- In `scene.py`: add `from typing import Any` (or `dict | None` typing) and field `portal: dict[str, Any] | None = None` to `SceneCard` (after `source_path` or alongside metadata) with plain-English comment.
- In `folder_scene.py`: update `_copy_card` to include `portal=card.portal` (and ensure non-file-backed durable portal cards fall through the existing preserve loop: `_is_file_backed` must remain False for portal cards with no `source_path`/`fs:` id; kind `"portal"` is not `"file"/"folder"`). No filesystem reads/writes added.

- [ ] **Step 6: Run tests to verify pass**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_folder_scene.py -v`  
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/scene.py hypergraph-easy-library/src/workspace_shell_dpg/folder_scene.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_folder_scene.py
git commit -m "feat(shell): add portal scene card metadata and merge preservation"
```

---

### Task 2: Persistence mapping for `portals[]` ↔ portal scene cards

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/persistence.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py`

**Interfaces (produces/consumes):**
- Consumes Task 1: `SceneCard.portal`, `SceneCard.kind=="portal"`.
- `save_shell_canvas(folder, data: Scene|ShellCanvasData) -> None`: writes v3 document where `cards` contains only non-portal durable cards/notes; `portals` contains serialized portal records derived from durable portal scene cards in `data.scene` (geometry/identity/label + portal metadata `target/mode/mutability/view_state/extensions` and preserved extra keys where practical). `canvas`/`proxies` unchanged.
- `load_shell_canvas(folder) -> ShellCanvasData`: for v3 (and tolerant handling), materializes each `portals[]` record into a portal `SceneCard` in `ShellCanvasData.scene.cards` (and may keep normalized records in `data.portals` consistent) with `kind="portal"`, `ephemeral=False`, `source_path=None`, geometry/label, and `portal` metadata; v1/v2/empty/missing sections still normalize safely.

- [ ] **Step 1: Write failing tests (save splits portals out of cards)**

In `test_workspace_shell_dpg_persistence.py` add:
- `test_save_writes_portal_scene_cards_to_portals_and_excludes_from_cards(tmp_path)` building a `Scene` with one durable note and one portal card (with approved-like metadata) and saving; assert on-disk JSON `version==3`, `cards` contains only the note (by placement_id), `portals` contains one record with matching `placement_id/x/y/w/h/label/kind` (or fields per chosen serialization) and `portal` metadata/target/mode/mutability, and `proxies` present.
- `test_save_derives_portals_from_scene_not_stale_shell_data(tmp_path)` saving `ShellCanvasData(scene=<scene with moved portal>, portals=[<old position>], proxies=[])` and asserting saved `portals` reflects scene geometry/metadata.

- [ ] **Step 2: Run to verify failure**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py -v -k "portal"`  
Expected: FAIL.

- [ ] **Step 3: Write failing tests (load materializes portals into scene, compatibility)**

Add:
- `test_load_materializes_portal_records_into_scene_cards(tmp_path)` writing a v3 sidecar with `cards=[]` and one `portals` record (placement_id/x/y/w/h/label/target/mode/mutability/view_state/extensions) and asserting `loaded.scene.find_card(...)` returns a `SceneCard` with `kind=="portal"`, correct geometry/label, `ephemeral is False`, `source_path is None`, and `portal` dict containing target/mode/mutability.
- `test_load_v3_without_portals_still_returns_empty_scene_and_lists(tmp_path)` (or equivalent) confirming missing/empty portals remain compatible.
- `test_portal_scene_cards_round_trip_through_save_load(tmp_path)` save scene with portal card, load, assert equivalent portal card and `portals` records; save again and assert stable.

- [ ] **Step 4: Run to verify failure**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py -v`  
Expected: FAIL on new portal cases.

- [ ] **Step 5: Implement minimal code**

- Add helpers, e.g. `_is_portal_card(card) -> bool`, `_portal_card_to_record(card) -> dict[str, Any]`, `_portal_card_from_record(record) -> SceneCard | None` (tolerant: skip/return None on unusable records without crashing). Serialize geometry/identity/label and include portal metadata dict/fields consistently with spec (`target/mode/mutability/view_state/extensions`).
- In `save_shell_canvas`: derive `portal_records` from `data.scene` durable portal cards and `card_records` from durable non-portal cards only; write `"portals": portal_records` (ignore stale `data.portals` for correctness) and `"cards": card_records`.
- In `load_shell_canvas`: after restoring card records, also materialize portal records into `scene.cards` as portal `SceneCard`s (avoid id collisions if necessary by skipping duplicates defensively) and return `ShellCanvasData` with consistent `portals` records.
- Keep `_card_to_dict/_card_from_dict` behavior for normal cards unchanged except avoiding portal leakage.

- [ ] **Step 6: Run tests to verify pass**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py -v`  
Expected: PASS (including existing v1/v2/v3 round-trips).

- [ ] **Step 7: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/persistence.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py
git commit -m "feat(shell): persist portal scene cards in portals envelope"
```

---

### Task 3: `add_portal` command, menu, and SceneState/adapter create flow

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/menu.py`
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_menu.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_commands.py` (or a closely related commands test module; add focused cases)

**Interfaces (produces):**
- `menu.add_portal_command(world_x, world_y, placement_id=None, placement_id_factory=..., w=200.0, h=140.0, label="Portal", target=..., mode="open_in_place", mutability="read_only_linked") -> Command` (or equivalent signature) builds `Command(name="add_portal", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={placement_id,x,y,w,h,label,kind="portal",representation_id=<stable>,ephemeral=False,source_path=None,note_text="",portal:{target,mode,mutability,view_state:{},extensions:{}}})` with stub target default (JSON-safe, e.g. `{"canvas_id": "stub", "kind": "placeholder"}` or similar consistent stub).
- `menu.build_canvas_menu(world_x, world_y, ...) -> MenuModel` includes **“Add portal placeholder”** action that builds `add_portal` (and still includes “Add note”).
- `SceneState._apply_command` handles `name=="add_portal"`: validates unique non-empty `placement_id`, finite numeric `x,y,w,h`, rejects malformed payload without side effects/history (dispatcher behavior), enforces `max(w, MIN_CARD_W)`/`max(h, MIN_CARD_H)`, appends durable portal `SceneCard`.
- Adapter `run_canvas_action` on committed `add_portal` selects new card, persists, redraws (no edit popup). `persist_now` saves `ShellCanvasData` with portals derived from current `scene` (e.g. collect portal records from portal scene cards) so creates/moves/resizes persist.

- [ ] **Step 1: Write failing tests (menu command/payload)**

In `test_workspace_shell_dpg_menu.py` add:
- `test_canvas_menu_includes_add_portal_placeholder_action()` asserting label present.
- `test_canvas_menu_add_portal_builds_view_local_reversible_command()` checking name/scope/reversible and payload `x,y,w==200.0,h==140.0,label=="Portal",kind=="portal",ephemeral False,source_path None,placement_id startswith "portal:"`.
- `test_canvas_menu_add_portal_payload_contains_portal_metadata_defaults()` asserting `payload["portal"]` has `mode=="open_in_place"`, `mutability=="read_only_linked"`, `view_state=={}`, `extensions=={}`, and a stub `target` present.
- `test_canvas_menu_add_portal_commands_get_unique_ids()` (and/or id factory support) mirroring add_note uniqueness.

- [ ] **Step 2: Run to verify failure**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_menu.py -v -k "portal"`  
Expected: FAIL.

- [ ] **Step 3: Write failing tests (SceneState/dispatch add_portal)**

In `test_workspace_shell_dpg_commands.py` (or a new focused test file if cleaner, but prefer existing) add helpers/payload for `add_portal` and tests:
- `test_add_portal_command_creates_durable_portal_card_via_dispatcher()` asserting `result.ok`, card in scene with `kind=="portal"`, geometry/label/defaults, `portal` metadata defaults, `ephemeral False`, history records `add_portal`.
- `test_add_portal_command_rejects_duplicate_or_missing_id()` (no side effects).
- `test_add_portal_command_rejects_malformed_geometry()` (non-numeric/non-finite -> rejected, no append).
- `test_add_portal_command_enforces_minimum_size()`.

- [ ] **Step 4: Run to verify failure**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_commands.py -v -k "portal"`  
Expected: FAIL.

- [ ] **Step 5: Implement minimal code**

- In `menu.py`: add `new_portal_placement_id()` returning `f"portal:{uuid.uuid4().hex}"`; add `add_portal_command(...)` (builds payload with stub target and metadata defaults) and wire “Add portal placeholder” `MenuItem/ActionDescriptor` into `build_canvas_menu` (keep “Add note”).
- In `adapter_dpg.py`: in `SceneState._apply_command` add `add_portal` branch mirroring `add_note` validation/id/geometry/min-size handling and appending `SceneCard(..., kind="portal", portal=payload.get("portal") or {...defaults...}, source_path=None, ephemeral=False, ...)`. In `run_canvas_action`, handle committed `add_portal` like add_note selection/persist/redraw but **without** `show_edit_popup`. Update `persist_now` to build `portals` list from current scene portal cards (serialize via same shape persistence expects, or call a shared helper) instead of stale `state["portals"]`; keep `proxies`/`canvas_doc` round-trip.
- In `persistence.py` (if helpful): expose/reuse a helper to serialize a portal `SceneCard` to record so adapter and save share logic (avoid duplication), without introducing DPG coupling.

- [ ] **Step 6: Run tests to verify pass**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_menu.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_commands.py -v`  
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/menu.py hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py hypergraph-easy-library/src/workspace_shell_dpg/persistence.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_menu.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_commands.py
git commit -m "feat(shell): add portal placeholder create command and menu flow"
```

---

### Task 4: Portal rendering and inspect hints

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py`
- Test: unit tests for pure/testable portal rendering helpers or text/hint formatting (add `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_portal_render.py` or extend an existing suitable adapter/render helper test module) — do not require live DPG.

**Interfaces (produces):**
- `render(...)` draws a **distinct** portal frame for cards with `kind=="portal"` (different fill/border/accent from normal cards) while preserving selection highlight; shows clipped/wrapped text containing at least `label`, a target hint derived from `card.portal.get("target")`, and mode hint from `card.portal.get("mode")` (e.g. `target: ...`, `mode: open_in_place`). No content projection.
- `show_inspect(card)` includes read-only portal details when card is a portal (label/placement/kind/position/size and `target/mode/mutability` hints) without mutation.
- Non-portal rendering (image/preview/note/default label) unchanged.

- [ ] **Step 1: Write failing tests for hint formatting / render-branch selection (pure)**

- If extracting helpers (recommended), e.g. `portal_hint_lines(card: SceneCard) -> list[str]` and/or `is_portal_card(card) -> bool` in a pure/testable location (`persistence.py` has `_is_portal_card` internal? prefer a small public/pure helper in `scene.py` or a dedicated pure helper module; alternatively test via a pure function added in adapter-safe way — but adapter imports dpg). Better: add `portal_hint_lines` in `workspace_shell_dpg/scene.py` or `workspace_shell_dpg/canvas_state.py`/new pure helper without dpg, or implement as simple logic and test via `SceneCard`+function.
- Add tests asserting hint lines include label and target/mode strings for a portal card and that non-portal cards are not treated as portals. (Adjust exact helper name/placement to project style; keep pure and DPG-free.)

- [ ] **Step 2: Run to verify failure**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit -v -k "portal_hint or portal_render or portal_frame"` (match chosen test names)  
Expected: FAIL.

- [ ] **Step 3: Implement rendering and inspect behavior**

- Add/implement pure hint helper(s) and portal detection helper used by render/inspect/save as appropriate.
- In `adapter_dpg.py` `render`: for portal cards, compute draw rect as usual, draw distinct rectangle style (e.g. unique fill/border colors, selection-aware), compose text from label + hints and draw via `_draw_card_text_lines` (or equivalent clipped/wrapped layout); ensure this branch does not fall through to image/preview/note/label in a conflicting way.
- In `show_inspect`: when portal, append/display target, mode, mutability (read-only) from `card.portal`.
- Keep all DPG calls in adapter only.

- [ ] **Step 4: Run tests to verify pass**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit -v -k "portal"`  
Expected: PASS for portal-focused tests.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py hypergraph-easy-library/src/workspace_shell_dpg/scene.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py <any new/updated portal render/hint test files>
git commit -m "feat(shell): render portal placeholder frames with hints"
```

(Include only files actually changed; if hint helper lives elsewhere, add that file.)

---

### Task 5: Verification, docs/state alignment, and cleanup

**Files:**
- Modify: `PROJECT_STATE.md`, `NEXT_STEPS.md`
- Modify (only if needed): `hypergraph-easy-library/src/workspace_shell_dpg/README.md`
- Create: `work_logs/YYYY-MM-DD_HH-MM_portal-placeholder-frames.md`

- [ ] **Step 1: Run full verification and coupling checks**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && ./tasks.sh test`  
Expected: PASS (all tests green).

Run coupling checks:
```bash
cd /home/kris/00___Castle/07__WorkShops/hypergraph && \
rg -n "import dearpygui|from dearpygui" hypergraph-easy-library/src/workspace_core hypergraph-easy-library/src/workspace_shell_dpg/scene.py hypergraph-easy-library/src/workspace_shell_dpg/persistence.py hypergraph-easy-library/src/workspace_shell_dpg/folder_scene.py hypergraph-easy-library/src/workspace_shell_dpg/menu.py hypergraph-easy-library/src/workspace_shell_dpg/canvas_state.py
```
Expected: no matches (adapter-only DPG).  
Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && rg -n "node_editor" hypergraph-easy-library/src/workspace_shell_dpg`  
Expected: no matches.

- [ ] **Step 2: Update state/queue docs**

- `PROJECT_STATE.md`: record completion of portal placeholder frames slice (render+select/move/resize+create, `add_portal`, scene-derived `portals[]` persistence split, folder-merge survival, distinct frame with label/target/mode hints) on `secondary-main` with HEAD/commit refs and test count; note manual DPG smoke not run if applicable and out-of-scope items unchanged.
- `NEXT_STEPS.md`: mark this #4 sub-slice done (or narrow #4) and keep remaining follow-ups: #2 Properties/attributes (read-only), #3 Ephemeral helper UX, and further #4 Canvas/portal UI/behavior (navigation/open-in-place/proxies/mutability/cycles/target picker) as appropriate.

- [ ] **Step 3: Add work log**

Create `work_logs/YYYY-MM-DD_HH-MM_portal-placeholder-frames.md` (current time) summarizing spec/approach, data model/mapping, commands/menu/adapter/render changes, persistence split and scene-derived save, tests/coupling results, and explicit out-of-scope limits.

- [ ] **Step 4: Optional README touch**

Update `hypergraph-easy-library/src/workspace_shell_dpg/README.md` only if needed to mention “Add portal placeholder” / portal frames (accurate, minimal).

- [ ] **Step 5: Commit**

```bash
git add PROJECT_STATE.md NEXT_STEPS.md work_logs/*portal-placeholder-frames*.md hypergraph-easy-library/src/workspace_shell_dpg/README.md
git commit -m "docs: record portal placeholder frames slice"
```

(Include README only if modified. Do not commit `.superpowers/` or `hypergraph-easy-library/src/.canvas/`.)

## Notes for implementers

- Follow TDD (red/green) per task; keep each commit logically scoped.
- Preserve unknown/extra portal record keys where practical during normalization/round-trip.
- Portal cards must not become file-backed cards and must not be emitted in `cards[]`.
- If `load_shell_canvas` is used by callers expecting only folder cards in `scene` before merge, ensure `initial_scene`/merge path still results in portal cards present (Task 1 merge preservation + load materialization cover this).
- Manual DPG UI smoke is recommended but may be environment-limited; record status in log/state.
