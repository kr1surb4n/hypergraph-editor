# Plan 3 (Step 2) — Filesystem Cards (Path/Name) Design

**Date:** 2026-11-11  
**Status:** Draft for approval  
**Branch:** `secondary-main` (`main` left clean until redesign work is merged)  
**Builds on:** Plan 3 thin foundation (`workspace_core.representations`, `workspace_shell_dpg` menu/scene/persistence/adapter), `docs/superpowers/specs/2026-11-10-plan-3-representation-foundation-design.md`  
**Spec context:** `docs/superpowers/specs/redesign/step-03-representation-system.md` (filesystem-first representations), `step-04-canvas-overlay-model.md`, `step-06-persistence-migration.md`

## Intent and why

Make the new drawlist shell show the real contents of an opened folder so there are actual filesystem objects to inspect and represent. The thin foundation proved contracts/registry/menu/commands and durable virtual notes, but the canvas still showed demo cards; this step turns it into a read-only, spatial view of a folder’s files and subfolders (path/name first) while preserving the command/dispatcher boundary and existing virtual-note behavior.

## Goals

- When a folder is opened, list its **direct** filesystem entries and show each as a card on the canvas (path/name), selectable, inspectable, and switchable via “Represent as…”.
- Add a **Path/name** representation (default for filesystem-backed cards; Fallback remains available) that clearly shows the entry name and distinguishes file vs folder.
- **Persist view state** for filesystem-backed cards (position, chosen representation) in the shell sidecar so reopening the folder restores placement/representation for entries that still exist, alongside durable virtual notes.
- **Merge** current directory listing (source of truth for which file-backed cards exist) with saved view state and persisted virtual notes: auto-layout new entries, overlay saved state onto matching entries, keep virtual notes, and omit entries that no longer exist on disk (without any filesystem mutation).
- Keep **Inspect** read-only and informative for file-backed cards (at least id, kind file/folder/note, source path/name when applicable, position/size, current representation).
- Keep the system **read-only toward the filesystem** in this slice.

## Non-goals

- No filesystem mutations: no create, rename, move, copy, or delete of files/folders, and no file content edits.
- No file content/text preview, no image display, and no properties/attributes representation in this slice (follow-on step-03 increments).
- No canvas/portal rendering beyond existing placeholders/intent; no full legacy `.canvas` migration.
- No hidden-files toggle UI, symlink following, or recursive listing in this slice (direct children only).
- No named relations, drag/drop file operations, or rich file-explorer commands.

## Anti-goals (what would make this a failure)

- Mutating the real filesystem (moving/renaming/deleting/writing files) as part of listing, rendering, or saving view state.
- Breaking durable virtual notes, their `.canvas` persistence, or the ephemeral-not-persisted distinction.
- Bypassing the `workspace_core.Dispatcher` for committed representation/placement changes.
- Coupling pure modules to DearPyGUI or introducing `node_editor`/legacy editor UI behavior.

## Constraints

- Work on `secondary-main`; do not merge into `main` until redesign work is ready.
- Follow project rules: plain-English comments above functions/logical steps, TDD for pure logic, atomic sidecar writes, no secrets/generated artifacts committed, conventional commits, update logs/state as required by repo workflow.
- Reuse existing seams: `workspace_core` commands/dispatcher/history/policies, `workspace_shell_dpg` scene/menu/persistence/adapter patterns.
- Read-only listing semantics consistent with project listing behavior: direct children, skip `.canvas`, do not follow symlinks, skip special/non-regular entries, sort by name, mark dotfiles; **default view shows non-hidden entries** in this slice (hidden-toggle deferred).
- Pure modules remain free of `dearpygui` imports; adapter remains the DPG edge.

## Approaches considered

1. **Filesystem-backed cards with persisted view overlay (chosen).** List the opened folder via a pure lister (reusing `hypergraph_easy.listing.list_entries` or an equivalent pure helper consistent with its rules), create file-backed `SceneCard` records with stable ids and relative source paths, add a Path/name representation, and on startup merge current listing + saved view state for matching paths + persisted virtual notes. Persist positions/representation choices for file-backed cards in `.canvas/shell_canvas.json` alongside virtual notes (versioned, atomic). *Tradeoff:* incremental, stable spatial feel, read-only and seam-aligned; sidecar schema grows.
2. **New core source/placement/proxy model first.** Introduce explicit filesystem source refs and placement/proxy structures aligned with Step 1/4 before rendering. *Tradeoff:* architecturally cleaner long-term but larger refactor/risk for this slice.
3. **Always-fresh listing, minimal persistence.** Show current entries each open but persist only virtual notes. *Tradeoff:* simple, but loses spatial/representation persistence for real files.

**Chosen:** Approach #1 (user-approved).

## Design (decided)

### 1) Filesystem entries as cards
- For each listed entry produce a card with: a stable `placement_id`/identity derived from its relative source path within the opened folder, `source_path` (relative) identifying the filesystem object, `kind` `file` or `folder`, and `label` = entry name.
- Default representation for file-backed cards is **Path/name** (new spec, registered in the shell registry; applicable to file-backed file/folder objects). Fallback remains applicable/selectable.
- Only non-hidden entries are shown by default in this slice (hidden-toggle deferred). Symlinks and special entries are not shown (per listing rules).

### 2) Startup merge and scene composition
- On open, build the scene by merging:
  1. **Current listing** — source of truth for which file-backed cards exist now.
  2. **Saved view overlay** — for matching file-backed entries (by `source_path`/stable id), restore saved position and `representation_id` (and other saved view fields as applicable).
  3. **Durable virtual notes** — restored as today, independent of filesystem listing.
- **New** filesystem entries receive an automatic layout position (simple deterministic layout; exact algorithm is a builder detail).
- Entries no longer present on disk are omitted from the scene (view follows reality); no files are deleted or modified. Virtual notes are unaffected by listing changes.
- No duplicate cards for the same source path.

### 3) Persistence (`.canvas/shell_canvas.json`)
- Extend the versioned shell sidecar (atomic temp+replace) to persist view state for durable, non-ephemeral cards including file-backed placements: store `source_path` (and/or an explicit object type marker) so file-backed cards can be distinguished from virtual notes and matched on reload. Continue storing placement, size/position, label, kind, `representation_id`, and note fields as relevant.
- **Virtual notes:** durable, persisted as before (canvas-local, no filesystem source). **Ephemeral:** never persisted. **File-backed cards:** their *view state* is persisted; the filesystem remains authoritative for existence and is never written by this slice.
- Loading must handle the current/previous shell sidecar format compatibly where reasonable (additive/ version-aware handling as a builder detail) so existing saved virtual notes are not lost.

### 4) Interaction and inspect
- File-backed cards participate in existing interactions: select, drag/move (committed as view-local `move_placement` via `Dispatcher`), and “Represent as…” (committed as view-local `set_representation` via `Dispatcher`), with persistence after committed durable changes.
- **Inspect** shows read-only info: placement id, object kind (file/folder/virtual note), source path/name when file-backed, position/size, and current representation (and note text when applicable). No file content reads/mutations.
- No file-explorer mutation actions (rename/move/copy/delete) are exposed.

### 5) Testing and verification
- Unit tests (TDD) for: pure listing/entry-to-card mapping as applicable, merge/overlay logic (new entries laid out, saved state restored for existing paths, missing paths omitted, virtual notes preserved, no duplicates), persistence round-trip including file-backed view records and continued virtual-note durability/ephemeral exclusion, Path/name representation applicability/default resolution for file-backed objects, and command-backed behavior where pure.
- Import/coupling checks: no `dearpygui` in pure modules; no `node_editor` in `workspace_shell_dpg`. Full suite run reported before completion.

## What’s left to the builder

- Exact `SceneCard`/record field names and `shell_canvas.json` versioning/migration details (additive/compatible) and the precise set of fields serialized for file-backed vs virtual-note cards.
- Stable id scheme for file-backed placements (derived from relative `source_path`) and any normalization rules.
- Auto-layout algorithm for newly discovered entries (simple, deterministic, non-overlapping enough for usability).
- Whether to implement listing via `hypergraph_easy.listing.list_entries` directly or a shell-local pure helper with equivalent rules (must satisfy read-only and coupling constraints).
- How Path/name renders (e.g. name prominence, folder/file visual distinction) within current drawlist capabilities and `view_kind`/hints.
- Inspect field formatting/details and any minor menu labeling consistent with existing UI.
- Dotfile visibility is off by default in this slice; toggle/UI deferred.

## Follow-on (next steps)

- Step-03 full representations on real objects: text preview, image display, properties/attributes (read-only first, gated edits later), canvas/portal placeholder behavior.
- Ephemeral helper objects as a distinct non-persisted kind in UX (beyond the data distinction already enforced).
- File-explorer operations and drag/drop semantics (separate, policy-gated slices), Step 04 portals/overlays, Step 06 persistence/migration breadth.
