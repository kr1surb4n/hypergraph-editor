# 2026-11-13 13:10 — Properties/attributes representation (read-only)

## Spec and approach

- Spec: `docs/superpowers/specs/2026-11-14-properties-representation-design.md`
- Plan: `docs/superpowers/plans/2026-11-14-properties-representation.md`
- Spec/plan committed as `99bc383` on `secondary-main`.

Implemented read-only Properties/attributes representations for file-backed file/folder cards as a small, DPG-free slice: a pure metadata helper formats display lines, representation specs/register/menu entries expose friendly and raw variants, and the drawlist adapter renders them as wrapped/clipped text reusing existing resize/reflow paths. Filesystem remains read-only (no edits, no file content reads, no persistence of derived metadata).

## Helper and formatting rules

- Pure helper `workspace_shell_dpg/properties.py` uses stdlib only (`pathlib`/`os.stat` metadata and `mimetypes` for type guessing); no extra deps and no file content reads.
- Both modes show the same four aligned fields: **Path**, **Kind/Type**, **Size**, **Modified**.
- **Friendly** (`properties`): simplified kind/type labels, human-readable size, local/locale-friendly modified time.
- **Raw** (`properties_raw`): explicit/raw values (bytes/epoch-style) with the same field set for easy comparison.
- **Folder size:** rendered as `—` in both friendly and raw modes (no recursive size computation).

## Representations, menu, and adapter render

- Registered `PROPERTIES_SPEC` (`id` `properties`, label `Properties`) and `PROPERTIES_RAW_SPEC` (`id` `properties_raw`, label `Properties (raw)`) for file-backed file/folder cards in `workspace_shell_dpg/representation_defaults.py` and menu choices, selectable via existing `set_representation`/persistence (defaults unchanged).
- Adapter renders properties cards as read-only wrapped/clipped text lines through the same drawlist sizing/reflow behavior as other text representations; no new Dispatcher commands and no `node_editor`.

## Tests and coupling

- Full suite: `./tasks.sh test` → **350 passed** (2026-11-13, on `secondary-main`, HEAD before docs commit `fcab04a`).
- Coupling checks (expected no matches, exit 1):
  - `rg -n "import dearpygui|from dearpygui" hypergraph-easy-library/src/workspace_core hypergraph-easy-library/src/workspace_shell_dpg/properties.py hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py hypergraph-easy-library/src/workspace_shell_dpg/scene.py hypergraph-easy-library/src/workspace_shell_dpg/persistence.py hypergraph-easy-library/src/workspace_shell_dpg/folder_scene.py hypergraph-easy-library/src/workspace_shell_dpg/canvas_state.py` → clean.
  - `rg -n "node_editor" hypergraph-easy-library/src/workspace_shell_dpg` → clean.
- Manual DPG UI smoke: **not run** (environment-limited).

## Out of scope / deferred

Unchanged / not implemented in this slice: editable properties, filesystem writes, recursive folder size, extra/extended metadata fields, or new Dispatcher commands. Deferred queue remains: ephemeral helper UX; further canvas/portal UI/behavior follow-ups (navigation/enter/open-in-place projection, breadcrumbs, proxy resolution/mirroring, mutability enforcement/gates UI, cycle detection/guards, copy-on-write, target picker); open portal destination; local `.canvas` images; targeted `editor/` & `hypergraph_easy/*` vs current comparison. Filesystem remains read-only except `.canvas`; DPG only at adapter edge; pure modules DPG-free.