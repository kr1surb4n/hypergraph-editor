# Portal set/pick target (Slice 1)

**Date:** 2026-11-14 16:51  
**Branch:** `secondary-main`  
**HEAD:** `1eaff0f` (implementation) + docs/state commit in this task  
**Spec:** `docs/superpowers/specs/2026-11-14-portal-set-target-design.md` (`450cb2e`)  
**Plan:** `docs/superpowers/plans/2026-11-14-portal-set-target.md` (`450cb2e`)  
**Execution:** native (`executing-plans`, TDD per task)

## Goal

Let users set or pick a portal placeholder’s destination folder path via a “Set target…” dialog (type/paste or folder Browse), store it as a path relative to the current canvas folder, and display/persist it clearly. Slice 1 only (no navigation/projection/resolution/validation).

## Decisions / behavior

- Context menu action **“Set target…”** on portal cards is an intent (`edit_portal_target`, payload `placement_id`); it opens the dialog without mutating state until confirm.
- Dialog: path `input_text` prefilled from current target path (or empty) + **Browse** directory selector + OK/Cancel.
- Typed paths treated as relative. Browsed absolute selections converted with `os.path.relpath(selection, state["folder"])` so `..` is allowed. **Any path allowed**, including non-existent; no existence/permission validation.
- Confirm: trim path; non-empty stores `{"path":"<relative>","kind":"folder_canvas"}`; empty/whitespace clears to stub `{"canvas_id":"stub","kind":"placeholder"}`. Other portal fields (`mode`, `mutability`, `view_state`, `extensions`, unknown keys) preserved.
- Display: `portal_hint_lines` and Inspect show target path when set, or `No target` for stub/missing/malformed targets; mode still shown.
- Command: `set_portal_target` (`CommandScope.VIEW_LOCAL`, `reversible=True`, payload `{placement_id, path}`) applied via `SceneState`/dispatcher; on success adapter persists derived portals and redraws.

## Implementation (commits)

1. `7493bbe` **feat(shell): add portal target display helpers** — `STUB_PORTAL_TARGET`, `_portal_metadata`, `portal_target_path`, `portal_target_display_text`, updated `portal_hint_lines` in `scene.py`; hint tests updated/added in `test_workspace_shell_dpg_scene.py`.
2. `96c4430` **feat(shell): preserve portal path targets in persistence** — persistence tests added confirming path-target/stub round-trip through save/load (`_normalized_portal_metadata` already preserved existing targets; no src change required).
3. `1ae9832` **feat(shell): add set portal target command** — `set_portal_target_command` in `menu.py`, `SceneState._apply_command` handling in `adapter_dpg.py`, DPG-free tests in `test_workspace_shell_dpg_portal_target.py`.
4. `1eaff0f` **feat(shell): add portal target dialog** — `edit_portal_target_command`, portal detection + “Set target…” menu item in `menu.py`; dialog (text+Browse/relpath), intent interception, and readable Inspect target in `adapter_dpg.py`.

## Tests and checks

- Task 1: `pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py -v` → **20 passed** (RED: 3 portal_hint failures).
- Task 2: targeted 2 passed; `pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py -v` → **24 passed**.
- Task 3: `pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_portal_target.py -v` → **3 passed** (RED: missing import).
- Task 4 / Task 5: `./tasks.sh test` → **357 passed**.
- Coupling checks: no `dearpygui` imports in `workspace_core` or pure `workspace_shell_dpg/{scene,persistence,menu}.py`; no `node_editor` in `workspace_shell_dpg`.

## Out of scope (deferred)

- Enter/navigate to destination + breadcrumbs (Slice 2), open-in-place projection, proxy resolution/mirroring, mutability gates/copy-on-write, cycle guards, target existence/permission validation.
- #4 local `.canvas` images and targeted `editor/` & `hypergraph_easy/*` vs current comparison.

## Notes

- Manual DPG UI smoke not run in this environment (dialog Browse/OK/Cancel flow, reload persistence).
- `.superpowers/sdd/2026-11-14-portal-set-target/` and `hypergraph-easy-library/src/.canvas/` left uncommitted/untracked as workspace artifacts.
