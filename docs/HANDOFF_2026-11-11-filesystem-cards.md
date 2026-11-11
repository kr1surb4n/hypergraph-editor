# Handoff — Filesystem Cards slice (2026-11-11)

Use this to resume in a new session.

## Current state
- **Repo:** `/home/kris/00___Castle/07__WorkShops/hypergraph`
- **Branch:** `secondary-main` (do **not** merge to `main` until redesign work is ready)
- **HEAD:** `e895c9c`
- **Tests:** `./tasks.sh test` → **231 passed** (green)

## What is done (this slice)
- **Real folder view (read-only):** opening a folder lists direct, non-hidden files/folders as cards (skips `.canvas`, symlinks, special entries; sorted). No filesystem mutations.
- **Path/name representation:** file-backed file/folder cards default to **Path/name** (name + file/folder distinction). **Fallback** available via “Represent as…”. Virtual notes keep **Virtual note** behavior.
- **Merge behavior:** startup = `build_folder_scene(folder, load_shell_canvas(folder))` — current listing is source of truth; saved view state overlays matching entries (position/size/representation/label); new entries auto-laid out; missing-on-disk entries omitted; durable virtual notes preserved; no duplicates.
- **Persistence (`.canvas/shell_canvas.json`):** versioned, atomic sidecar stores durable view state for file-backed cards (`source_path`, placement, representation, etc.) and durable virtual notes; backward-compatible load of v1 virtual-note saves; **ephemeral never persisted**.
- **Interaction/Inspect:** select, drag/move, “Represent as…” committed via `workspace_core.Dispatcher` and persisted; Inspect shows read-only info (id, kind file/folder/note, source path/name, position/size, representation, note text when applicable).
- **Boundaries:** pure modules DPG-free; no `node_editor`; filesystem read-only.

## Key commits (this slice)
- `fafc605` `feat(workspace-shell-dpg): persist file-backed card view state`
- `f14d513` `feat(workspace-shell-dpg): add path/name representation for filesystem cards`
- `e561520` `feat(workspace-shell-dpg): merge folder listing with saved view state`
- `cd3237e` `feat(workspace-shell-dpg): show folder entries as path/name cards`
- `14396ca` `fix(workspace-shell-dpg): force durable file-backed merge cards and literal sizes`
- `6c32bbb` `fix(workspace-shell-dpg): robust canvas version and non-lossy source paths`
- `e895c9c` `refactor(workspace-shell-dpg): align file-backed guards and cleanup startup exports`

## Key files
- Design: `docs/superpowers/specs/2026-11-11-plan-3-filesystem-cards-design.md`
- Plan: `docs/superpowers/plans/2026-11-11-plan-3-filesystem-cards.md`
- Redesign context: `docs/superpowers/specs/redesign/step-03-representation-system.md`
- Shell (DPG adapter): `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py`
- Scene/merge: `hypergraph-easy-library/src/workspace_shell_dpg/scene.py`, `folder_scene.py`
- Persistence: `hypergraph-easy-library/src/workspace_shell_dpg/persistence.py`
- Representations/menu: `hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py`, `menu.py`
- Core contracts/dispatch: `hypergraph-easy-library/src/workspace_core/representations.py`, `dispatcher.py`
- Listing helper (pure, read-only): `hypergraph-easy-library/src/hypergraph_easy/listing.py`
- Tutorial: `docs/tutorials/extending-representations.md`

## How to run / verify
- **Tests:** `./tasks.sh test` (or `./tasks.sh test-unit` from repo root as configured)
- **Manual shell (needs display):** `cd hypergraph-easy-library && ../.venv/bin/python -m workspace_shell_dpg [folder]`
  - Expect real files/folders as Path/name cards; select/drag/“Represent as…”/Inspect work; view state persists in `.canvas/shell_canvas.json`; virtual notes persist; no filesystem mutations.
- **Legacy editor:** `python -m editor [FOLDER]`

## Constraints to preserve
- Work on `secondary-main`; keep `main` clean until redesign work is ready.
- Filesystem read-only in this slice (no file ops/content edits).
- Committed view-state changes go through `workspace_core.Dispatcher`.
- Durable virtual notes persisted in `.canvas`; ephemeral never persisted.
- Pure modules stay DPG-free; no `node_editor` in `workspace_shell_dpg`.
- Conventional commits; run `./tasks.sh test` before finishing changes.

## Next steps (step by step, recommended order)
1. **Text preview representation (read-only)** — recommended next: preview text file contents without editing files.
2. **Image display representation (read-only)** — render supported images.
3. **Properties/attributes representation (read-only first)** — metadata view (size/type/mtime/path), edits later gated.
4. **Canvas/portal placeholder** — nested canvas/portal scaffolding (Step 4 direction).
5. **Ephemeral helper UX** — clearer non-persisted helpers in UI.
6. **Later:** file-explorer ops/drag-drop (policy-gated), richer portals, broader Step 6 persistence/migration.

## Non-blocking note
- Out-of-scope observation from final re-review: `persistence.py` keeps `VERSION=2`/`SUPPORTED_VERSIONS=(1,2)` despite source_path write-semantics change in the fix wave (no version bump done).
