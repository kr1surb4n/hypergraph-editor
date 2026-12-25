# 2026-11-13 11:17 — Portal placeholder frames

## Spec and approach

- Spec: `docs/superpowers/specs/2026-11-13-portal-placeholder-frames-design.md`
- Plan: `docs/superpowers/plans/2026-11-13-portal-placeholder-frames.md`
- Slice setup: `8fd914b` (design + plan) on `secondary-main`.

Implemented portal placeholder frames as a UI+state+persistence sub-slice of #4 (canvas/portal): durable portal cards are first-class scene objects that can be created, selected, moved, resized, rendered distinctly, and round-tripped via the `portals[]` envelope without adding navigation, projection, proxy resolution, or mutability enforcement.

## Data model and mapping

- `SceneCard` carries portal metadata (`portal: PortalPlacement | None`) so portal cards remain view-local scene state alongside regular cards (`de5b1f7`).
- Folder-merge preservation/copy keeps durable portal cards present when merging listed folder cards with saved shell state (`de5b1f7`).
- Persistence normalizes/materializes `portals[]` records into portal scene cards on load and derives `portals[]` from the scene on save (`c23248d`, fix `b32cc4e`). Portal cards are emitted only in `portals[]` and never in `cards[]`; portals are always derived from scene to avoid stale records. v1/v2/v3 envelope compatibility preserved; `canvas`/`proxies` unchanged.

## Commands, menu, adapter, and render

- `add_portal` command/menu action (“Add portal placeholder”) creates a portal card with defaults: `portal:<uuid>` id, 200×140 placement, label “Portal”, stub `target_id`, mode `open_in_place`, mutability `read_only_linked` (`817f44e`).
- `SceneState` handles portal create/update as view-local reversible state with validation/min-size constraints; adapter create flow selects/persists/redraws without `node_editor`, and `persist_now` saves scene-derived portals (`817f44e`).
- Distinct portal frame render branch draws a portal-specific frame with clipped/wrapped label plus target/mode hints (selection-aware). Inspect shows read-only portal target/mode/mutability. Non-portal rendering unchanged. Hint formatting kept in a pure helper (DPG-free) (`01dea46`).

## Tests and coupling

- Full suite: `./tasks.sh test` → **339 passed** (2026-11-13, on `secondary-main`).
- Coupling checks (expected no matches):
  - `rg -n "import dearpygui|from dearpygui" hypergraph-easy-library/src/workspace_core hypergraph-easy-library/src/workspace_shell_dpg/scene.py hypergraph-easy-library/src/workspace_shell_dpg/persistence.py hypergraph-easy-library/src/workspace_shell_dpg/folder_scene.py hypergraph-easy-library/src/workspace_shell_dpg/menu.py hypergraph-easy-library/src/workspace_shell_dpg/canvas_state.py` → clean.
  - `rg -n "node_editor" hypergraph-easy-library/src/workspace_shell_dpg` → clean.
- Manual DPG UI smoke: **not run** (environment-limited).

## Explicit out-of-scope limits

Unchanged / not implemented in this slice: navigation and enter/open-in-place projection behavior, proxy resolution/mirroring, mutability enforcement/gates/copy-on-write, cycle guards, and target picker. Filesystem remains read-only except `.canvas` sidecar view state; DPG only at adapter edge; pure modules DPG-free; no `node_editor` in `workspace_shell_dpg`. Portals persisted only in `portals[]`, never in `cards[]`.
