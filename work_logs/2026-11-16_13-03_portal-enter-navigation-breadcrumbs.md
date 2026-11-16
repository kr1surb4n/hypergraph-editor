# Portal enter/navigate + breadcrumbs (Slice 2)

**Date:** 2026-11-16 13:03  
**Branch:** `secondary-main`  
**HEAD:** `71797b4` (feature) + `5db9ad6` (chore: remove tracked non-test `.canvas` sidecars) + docs/state commit in this task  
**Scope:** Slice 2 of portal UI/behavior follow-ups (enter/navigate to destination + breadcrumbs). User opted to “dive in” with reasonable defaults.

## Goal

Allow entering a portal’s destination folder canvas and navigating back via breadcrumbs, building on Slice 1 path targets.

## Decisions / defaults

- **Trigger:** portal context menu **Enter** (`enter_portal` intent, adapter-handled navigation, not a persisted scene command).
- **Navigation model:** primary view switch (file-manager-like) into the resolved destination folder canvas; clickable breadcrumb trail for jumping back to prior locations.
- **Resolution:** target path read from portal metadata and resolved relative to current canvas folder (`resolve_portal_target_folder` allows `..`).
- **Failure behavior:** unset/no path target or resolved path not a directory shows a clear message and stays put (no crash, no switch).
- **State handling:** persist current canvas before leaving/jumping back; load destination via `load_shell_canvas` + `build_folder_scene`; replace scene contents, reset camera/zoom, clear preview/image caches and drag/resize previews, reset command history/dispatcher for the entered canvas, keep registry; update breadcrumbs. Camera/history per location not preserved (minimal default).

## Implementation

- `hypergraph-easy-library/src/workspace_shell_dpg/navigation.py`: DPG-free helpers `resolve_portal_target_folder`, `portal_target_path_value`, `breadcrumb_label`.
- `hypergraph-easy-library/src/workspace_shell_dpg/menu.py`: `enter_portal_command` intent and portal menu item **Enter** (added before **Set target…**).
- `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py`: navigation state (`nav` trail), `show_message`, `replace_scene_contents`, `render_breadcrumbs`, `activate_folder`, `navigate_to_folder`, `go_to_nav_index`, `enter_portal`, intent handling, breadcrumb bar UI above drawlist and resize adjustment.
- `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_navigation.py`: unit tests for resolve/path extraction/breadcrumb label.

## Tests and checks

- `pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_navigation.py -v` → **3 passed**.
- `./tasks.sh test` → **360 passed**.
- Manual DPG UI smoke not run in this environment (Enter flow, messages, breadcrumb clicks/back jumps, persistence across navigation).

## Out of scope (deferred)

- Open-in-place projection (Slice 3), proxy resolution/mirroring (Slice 4), mutability gates/copy-on-write (Slice 5), cycle guards (Slice 6).
- Double-click enter, per-location camera/history restore, path existence validation beyond “is directory” on enter.
- #4 local `.canvas` images; targeted `editor/` & `hypergraph_easy/*` vs current comparison.

## Notes

- `5db9ad6` removed tracked non-test `.canvas` sidecars (`docs/.canvas/canvas.json`, `editor/.canvas/canvas.json`, `hypergraph-easy-library/.canvas/canvas.json`) as requested earlier; `hypergraph-easy-library/tests/fixture_folder/**/.canvas` kept. Untracked `hypergraph-easy-library/src/.canvas/` not committed.
