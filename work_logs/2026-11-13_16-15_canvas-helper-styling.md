# 2026-11-13 16:15 — Canvas-only saved helper styling

## Clarified intent and spec

- Queue item “Ephemeral helper UX — clearer non-persisted helpers in UI” was clarified: **canvas-only saved helpers** are objects not in the opened folder but persisted in `.canvas/` as user descriptions (i.e. **virtual notes** and **portal placeholders**), not session-only/unsaved objects.
- Spec (approved, approach **A**): `docs/superpowers/specs/2026-11-13-canvas-helper-styling-design.md`
- Plan (native execution): `docs/superpowers/plans/2026-11-13-canvas-helper-styling.md`
- Spec/plan committed as `4588a22` on `secondary-main`.

## Approach and palette

UI-only styling change in `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py` `render(...)` so each helper type is visually distinct from the other and from folder-backed/regular cards (selection highlight kept consistent):

- **Virtual notes** (canvas-only saved notes): warm/amber frame — unselected fill `(90,75,45,230)` / border `(210,170,90,255)`, selected fill `(120,95,55,230)` / border `(255,220,120,255)`.
- **Portal placeholders:** cool teal/blue-green frame (replaced prior palette) — unselected fill `(45,80,85,230)` / border `(100,210,200,255)`, selected fill `(60,105,110,230)` / border `(255,220,120,255)`.
- **Folder-backed/regular cards:** unchanged neutral styling.

No behavior, persistence, command, menu, or content-rendering changes; no creation of ephemeral (non-persisted) helpers.

## Files changed

- `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py` — apply dedicated frame colors for portal placeholders and canvas-only virtual note helpers; keep regular card styling and content branches unchanged.

## Verification

- `./tasks.sh test` → **350 passed** (on `secondary-main`, after styling commit `83c1508`).
- `rg -n "node_editor" hypergraph-easy-library/src/workspace_shell_dpg` → no matches.
- Manual DPG UI smoke: **not run** (environment-limited).

## Out of scope / deferred

No labels/badges/text added (styling only). Deferred queue unchanged: further canvas/portal UI/behavior follow-ups (#3 open portal destination, #4 local `.canvas` images), targeted `editor/` & `hypergraph_easy/*` vs current comparison. Filesystem read-only except `.canvas`; DPG only at adapter edge; pure modules DPG-free.