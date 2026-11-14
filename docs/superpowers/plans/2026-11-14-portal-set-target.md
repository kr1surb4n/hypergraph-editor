# Portal Set/Pick Target Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let users set or pick a portal placeholder’s destination folder path (type/paste or browse) via a “Set target…” dialog, store it as a path relative to the current canvas folder in portal metadata, and display/persist it clearly.

**Architecture:** Add pure helpers for portal target values and hint/display text, extend persistence normalization to preserve path targets, add a reversible view-local `set_portal_target` command handled in `SceneState`, and wire a portal context-menu intent in the adapter to a DPG dialog (text field + folder Browse) that dispatches the command and persists. No navigation/projection/resolution; filesystem remains read-only except `.canvas` saves.

**Tech Stack:** Python 3.13, `os.path`/`pathlib`, Dear PyGui dialog/file dialog (adapter edge), existing `workspace_core` Command/Dispatcher/History, `workspace_shell_dpg` scene/menu/persistence/adapter, pytest.

**Spec:** `docs/superpowers/specs/2026-11-14-portal-set-target-design.md`

## Global Constraints

- Slice 1 only: set/pick/display/persist portal target. **No** enter/navigate, open-in-place projection, breadcrumbs, proxy/reference resolution or mirroring, mutability enforcement/gates/copy-on-write, cycle guards, or path existence/permission validation.
- Target stored as **path relative to the current canvas folder**. Typed paths treated as relative; browsed absolute paths converted to relative to `state["folder"]` (allow `..`). **Any path allowed**, even if non-existent.
- **Empty/whitespace** confirmed path clears target to stub placeholder `{"canvas_id": "stub", "kind": "placeholder"}`.
- Path target shape: `{"path": "<relative_path>", "kind": "folder_canvas"}` (JSON-safe), preserving other portal fields (`mode`, `mutability`, `view_state`, `extensions`, unknown keys).
- DPG/dearpygui only at adapter edge (`adapter_dpg.py`); pure modules (`scene.py`, `persistence.py`, `menu.py`, `workspace_core`) remain DPG-free. No `node_editor` APIs in `workspace_shell_dpg`.
- Filesystem read-only except normal `.canvas` view-state persistence.
- Style: plain-English comment above every function and above non-obvious logical steps; keep accurate. Conventional commits. Run `./tasks.sh test` before finishing.

## Review Focus

1. **Target storage/clearing semantics:** confirm stores trimmed relative path as `{"path": ..., "kind": "folder_canvas"}`; empty/whitespace clears to stub `{"canvas_id":"stub","kind":"placeholder"}`; other portal fields preserved; no existence validation.
2. **Relative-path handling:** typed paths treated as relative; browsed absolute paths converted relative to current canvas folder (allowing `..`); conversion used consistently in dialog confirm/browse flow.
3. **Display correctness:** portal hint lines and Inspect show target path clearly when set and a clear “No target”/stub indication when unset; existing stub/malformed cases remain readable.
4. **Persistence/normalization round-trip:** path targets and cleared stub targets round-trip through `save_shell_canvas`/`load_shell_canvas` without loss/corruption; existing portal records still load/save correctly.
5. **Command/menu/UI wiring isolation:** `set_portal_target` is reversible view-local, applied via `SceneState`/dispatcher and persisted on success; “Set target…” is offered for portal cards and opens dialog (intent) without mutating state until confirm; non-portal behavior unchanged.

## File Structure

- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/scene.py` — pure helpers for stub/path target handling and portal hint display text.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/persistence.py` — preserve/normalize path-shaped portal targets in metadata normalization (and keep stub defaults).
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/menu.py` — `set_portal_target` command factory, set-target intent/menu item helpers, include “Set target…” in portal card context menu.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py` — handle `set_portal_target` in `SceneState`, show portal target dialog (text + Browse), handle set-target intent, improve Inspect target display.
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py` — hint/target helper behavior.
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py` — path-target normalization/round-trip.
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py` and/or `test_workspace_shell_dpg_menu.py` (if present; else appropriate existing menu/command tests) — menu item/command factory as feasible.
- Test (optional/adapter-feasible): `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene_commands.py` or existing command/state tests — `set_portal_target` apply behavior.
- Docs/state/log (final task): `PROJECT_STATE.md`, `NEXT_STEPS.md`, `work_logs/YYYY-MM-DD_HH-MM_portal-set-target.md`, optionally `README.md`.

---

### Task 1: Portal target helpers and hint display

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/scene.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py`

**Interfaces (produces):**
- `STUB_PORTAL_TARGET: dict[str, str]` (or equivalent constant/factory) = `{"canvas_id": "stub", "kind": "placeholder"}` in `workspace_shell_dpg.scene` (or clearly accessible for reuse).
- `portal_target_path(card_or_portal: SceneCard | dict | None) -> str | None` returning the target path string when `portal.target` is a dict with a string `"path"` key, else `None`.
- `portal_target_display_text(card: SceneCard) -> str` returning the target path when set, else `"No target"` (clear stub/unset indicator).
- `portal_hint_lines(card: SceneCard) -> list[str]` updated to include label, target display (path or “No target”), and mode (e.g. `["Portal", "target: <path|No target>", "mode: ..."]`).

**Consumes:** existing `SceneCard.portal` metadata shape (dict or None).

- [ ] **Step 1: Write failing tests for path target hints and stub/unset display**

In `test_workspace_shell_dpg_scene.py` add:
- `test_portal_hint_lines_show_path_target_when_set()` — portal card with `portal={"target": {"path": "../maps", "kind": "folder_canvas"}, "mode": "open_in_place"}` yields lines including label, `target: ../maps` (or equivalent clear path text), and `mode: open_in_place`.
- `test_portal_hint_lines_show_no_target_for_stub_or_missing()` — stub target `{"canvas_id":"stub","kind":"placeholder"}` and/or missing/None target yields clear “No target”/unset indication (not raw dict noise), with mode still shown.

- [ ] **Step 2: Run to verify failure**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py -v -k "portal_hint"`  
Expected: FAIL (new expectations not met).

- [ ] **Step 3: Implement minimal code**

- In `scene.py`, add helpers (with plain-English comments): detect path target (`isinstance(target, dict)` and `"path"` is a string), return display text (path or `"No target"`), define/reuse stub target constant for clarity.
- Update `portal_hint_lines` to use `portal_target_display_text` for the target line while keeping label and mode behavior. Preserve defensive handling for malformed portal metadata.

- [ ] **Step 4: Run tests to verify pass**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py -v`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/scene.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py
git commit -m "feat(shell): add portal target display helpers"
```

---

### Task 2: Persistence normalization and round-trip for path targets

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/persistence.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py`

**Interfaces (produces):**
- `_normalized_portal_metadata` / load-save path preserves a set path target `{"path": "<relative>", "kind": "folder_canvas"}` (and keeps other portal keys) while still defaulting missing target to stub.

**Consumes:** existing `portal_card_to_record`, `_portal_card_from_record`, `_normalized_portal_metadata`, v3 envelope behavior.

- [ ] **Step 1: Write failing tests**

Add to `test_workspace_shell_dpg_persistence.py`:
- `test_portal_path_target_round_trips_through_save_load(tmp_path)` — save a scene with a portal card whose `portal.target == {"path": "../other", "kind": "folder_canvas"}` (and mode/mutability/view_state/extensions set), load back and assert card + `loaded.portals[0]["portal"]["target"]` equal the path target and other fields preserved.
- `test_save_writes_cleared_stub_target(tmp_path)` (or equivalent) — portal with stub target `{"canvas_id":"stub","kind":"placeholder"}` round-trips as stub (not coerced incorrectly).

- [ ] **Step 2: Run to verify failure**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py -v -k "path_target or cleared_stub_target"`  
Expected: FAIL if behavior differs, or identify needed normalization; ensure tests reflect spec.

- [ ] **Step 3: Implement minimal code**

- Adjust `_normalized_portal_metadata` only as needed so path targets are preserved (current `setdefault("target", stub)` keeps an existing target; ensure non-dict/malformed cases still get safe defaults without breaking valid path dicts). Do not drop unknown keys.

- [ ] **Step 4: Run tests to verify pass**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py -v`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/persistence.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py
git commit -m "feat(shell): preserve portal path targets in persistence"
```

---

### Task 3: Set-target command and SceneState apply

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/menu.py` (command factory / intent helpers as needed)
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py` (`SceneState._apply_command`)
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_portal_target.py` (new, DPG-free command/state tests) or extend existing suitable test module

**Interfaces (produces):**
- `set_portal_target_command(placement_id: str, path: str) -> Command` in `workspace_shell_dpg.menu` (or clear location) with `name="set_portal_target"`, `scope=CommandScope.VIEW_LOCAL`, `reversible=True`, `payload={"placement_id": placement_id, "path": path}`.
- `SceneState._apply_command` handles `"set_portal_target"`: trims `path`; if empty sets `card.portal["target"]` to stub `{"canvas_id":"stub","kind":"placeholder"}` else sets `{"path": <trimmed>, "kind":"folder_canvas"}`; preserves other portal keys/mode/mutability/view_state/extensions; returns `True` on success, `False` for missing card/invalid payload/non-portal misuse as appropriate.

**Consumes:** `SceneCard.portal` dict, stub target shape, `Dispatcher`/`Command`/`CommandScope`.

- [ ] **Step 1: Write failing tests**

Create/extend DPG-free tests (import `Scene`, `SceneCard`, `SceneState` from adapter/scene as in existing style, or `Dispatcher`+`SceneState`) to cover:
- `test_set_portal_target_sets_path_and_preserves_other_portal_fields()` — dispatch/apply sets path target `{"path":"../maps","kind":"folder_canvas"}` and keeps mode/mutability/view_state/extensions.
- `test_set_portal_target_clears_to_stub_on_empty_path()` — empty/whitespace path sets stub target.
- `test_set_portal_target_rejects_missing_or_unknown_card()` — returns not applied/ok False for unknown placement or malformed payload.

- [ ] **Step 2: Run to verify failure**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit -v -k "set_portal_target"`  
Expected: FAIL.

- [ ] **Step 3: Implement minimal code**

- Add `set_portal_target_command` in `menu.py` (and export/import as needed).
- In `SceneState._apply_command`, add handling for `set_portal_target`: validate payload/card, ensure `card.portal` is a dict (copy/normalize minimally without dropping keys), apply trimmed path or stub target, preserve other keys.
- Add plain-English comments.

- [ ] **Step 4: Run tests to verify pass**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit -v -k "set_portal_target"`  
Expected: PASS. Then run `./tasks.sh test` if convenient.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/menu.py hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_portal_target.py
git commit -m "feat(shell): add set portal target command"
```

(Adjust test file path/name to what was created; include only changed/added files.)

---

### Task 4: “Set target…” menu item and adapter dialog (intent + Browse)

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/menu.py`
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py`
- Test: extend existing menu/context-menu tests if straightforward (DPG-free); dialog/Browse UI verified manually

**Interfaces (produces/consumes):**
- Context menu for portal cards includes **“Set target…”** action as an intent command `name="edit_portal_target"` (payload with `placement_id`) alongside existing actions/Inspect as appropriate.
- Adapter intercepts `edit_portal_target` in `run_card_action` (like `edit_note`): opens modal dialog with path `dpg.add_input_text` prefilled from current portal target path (or empty), **Browse** button opening DPG directory selector, **OK** dispatching `set_portal_target_command(placement_id, entered_path)` (converting browsed absolute selection to `os.path.relpath(selection, state["folder"])` before filling/confirming as per flow) and on success `persist_now()`/`redraw()`, **Cancel** closes without change.
- Inspect shows readable target path or “No target” (use `portal_target_display_text`/helpers, not raw dict repr).

**Notes:** DPG dialog/file-dialog callbacks run in UI context; ensure selected directory path is converted relative to `state["folder"]`. No existence validation.

- [ ] **Step 1: Add menu item for portal cards (and failing test if feasible)**

- Add helper(s) in `menu.py` to detect portal targets and build a “Set target…” `MenuItem`/`ActionDescriptor` producing the intent command.
- Update `build_context_menu` to include “Set target…” for portal cards (placement present). If an existing DPG-free menu test module is suitable, add/update a test asserting portal context menu contains “Set target…” and note intent; otherwise proceed with implementation and rely on regression tests.

- [ ] **Step 2: Implement adapter dialog and intent handling**

- In `adapter_dpg.py`, add `show_set_portal_target_dialog(card)` (or equivalent): modal window, text input prefilled with current path (`portal_target_path` or empty), Browse button -> `dpg.add_file_dialog(directory_selector=True, ...)` callback converts selection to relative-to-folder and sets input value, OK reads/trim-dispatches `set_portal_target` and closes/persists/redraws on success, Cancel closes.
- Intercept the set-target intent command name in `run_card_action` to call dialog and return.
- Update Inspect to display `Target: {portal_target_display_text(card)}` (or equivalent readable text) for portal cards.

- [ ] **Step 3: Run tests**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && ./tasks.sh test`  
Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/menu.py hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py [any menu test files modified]
git commit -m "feat(shell): add portal target dialog"
```

(Manual DPG UI smoke when available: open “Set target…” on portal, type/paste relative path, browse folder -> relative path filled, OK persists and updates hints/Inspect, Cancel no-op, empty clears to “No target”, non-existent/`..` allowed, reload preserves.)

---

### Task 5: Verification, docs/state alignment, and cleanup

**Files:**
- Modify: `PROJECT_STATE.md`, `NEXT_STEPS.md`
- Create: `work_logs/YYYY-MM-DD_HH-MM_portal-set-target.md`
- Modify (only if needed): `hypergraph-easy-library/src/workspace_shell_dpg/README.md`

- [ ] **Step 1: Run full verification and coupling checks**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && ./tasks.sh test`  
Expected: PASS.

Run coupling checks (no matches): `rg -n "import dearpygui|from dearpygui" hypergraph-easy-library/src/workspace_core hypergraph-easy-library/src/workspace_shell_dpg/scene.py hypergraph-easy-library/src/workspace_shell_dpg/persistence.py hypergraph-easy-library/src/workspace_shell_dpg/menu.py` and `rg -n "node_editor" hypergraph-easy-library/src/workspace_shell_dpg`.

- [ ] **Step 2: Update state/queue docs**

- `PROJECT_STATE.md`: record Slice 1 (set/pick portal target) complete — “Set target…” dialog (type/paste + folder Browse), targets stored as relative paths to current canvas folder (`{"path":"...","kind":"folder_canvas"}`), any path allowed (incl. non-existent/`..`), empty clears to stub, hints/Inspect updated, reversible `set_portal_target` command, persistence round-trip; no navigation/projection/resolution. Note commits/HEAD, test count, manual smoke status.
- `NEXT_STEPS.md`: mark target-setting slice progress under canvas/portal follow-ups (or add completed item) and keep remaining follow-ups clear: **enter/navigate to destination + breadcrumbs** next logical step (Slice 2), then open-in-place projection, proxy resolution/mirroring, mutability gates/copy-on-write, cycle guards; deferred #4 local `.canvas` images and targeted `editor/`/`hypergraph_easy/*` comparison still consistent.

- [ ] **Step 3: Add work log and optional README touch**

Create `work_logs/YYYY-MM-DD_HH-MM_portal-set-target.md` summarizing spec/decisions (A+C, relative paths, any path, dialog flow), implementation (helpers, normalization, command, menu/intent, dialog/browse, display), tests/coupling, and out-of-scope. Update README only if needed to mention “Set target…” for portals.

- [ ] **Step 4: Commit**

```bash
git add PROJECT_STATE.md NEXT_STEPS.md work_logs/*portal-set-target*.md hypergraph-easy-library/src/workspace_shell_dpg/README.md
git commit -m "docs: record portal set target slice"
```

(Include README only if modified. Do not commit `.superpowers/` or `hypergraph-easy-library/src/.canvas/`.)

## Execution Handoff

After saving and self-reviewing the plan, ask the user to review and choose an execution method (**Subagent-driven** or **Native**) before implementation, unless an execution method has already been supplied.
