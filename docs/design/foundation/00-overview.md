# Redesign Overview — Infinite Canvas / Extensible Object Workspace

**Status:** Draft design for review (no production code in this step).  
**Date:** 2026-11-09  
**Approach:** 2 — strangler redesign, new core + DearPyGUI shell, no `node_editor`.  
**UI toolkit (default assumption):** DearPyGUI 2.3.1, replacing only node-editor interaction with DPG primitives (`drawlist`, handlers, widgets/overlays as needed).

## Why this redesign exists

Code-first analysis of the current app (`hypergraph-easy-library/src/hypergraph_easy/*`, `editor/*`) found:
- No unified control system: mutations happen in `Canvas` methods, `editor/actions.py`, and many `editor/window.py` handlers.
- No undo/redo: no command stack/history/inverse operations; saves are immediate after actions.
- Weak separation: `Element` mixes identity, URI, presentation, graph/box/group/bridge/fingerprint concerns; `Canvas` mixes document state, layout, traversal, group/container behavior; `editor/window.py` (1178 lines) mixes UI state, rendering, domain-ish mutations, and persistence timing.
- A separate op/merge layer exists (`hypergraph_easy/merge.py`) but is not wired as the main mutation path.
- The current editor depends on DearPyGUI `node_editor`/nodes and fights them (custom hit-testing, global handlers, resize workarounds). The user wants an infinite canvas that does not lose its shape and is not constrained by `node_editor`.

## Vision (agreed direction)

- **Infinite canvas** with stable world coordinates/pan/zoom and custom rendering/interaction.
- **File/filesystem-first scope (foundation):** to keep the app small, initial representations and actions focus on files and the filesystem — showing contents, reading attributes/information, displaying images, showing path/filename, and safe file-explorer operations. The representation system remains **extensible** for later kinds (editors, runners, relations-as-views, etc.).
- **Objects/elements** can have **any extensible representation** chosen via right-click (and other affordances). A “node”/graph edge view is just another representation, not the primary model.
- **Representation defines actions.** Click/drag/move/keyboard behavior depends on the active representation (e.g. dragging a `filepath` representation may offer move/copy/link semantics).
- **Navigation/nesting:** enter/navigate the main canvas by default (file-manager feel, spatial). Open canvases **in place** as portal/frame overlays. Both “look inside” and “open in place” are valid actions.
- **Virtual-canvas / projection model:**
  - **Overlay/proxy projection:** a portal/child canvas can be local to the current canvas. It has its own **position, representation, and presentation**. **Data/values are linked to the original and read-only by default**. Data changes are possible after explicitly enabling read-write. The virtual-canvas source location is a read-only reference. Object location changes require explicit enablement/special commands. A **real copy** onto the main canvas becomes fully editable/independent.
  - **Local grouping virtual-canvas (simple):** a local-only, no-reference, non-file grouping element for objects on the main canvas. Grouped objects are hidden visually when collapsed/grouped as designed; this is view/grouping state, not a filesystem move.
- **Virtual elements (kept conceptually, redesigned cleanly):** links/proxies/virtual references, and notes that live on the canvas (not as files) are first-class workspace objects.
- **Connections:** default is **reference/proxy** (same element used across locations/canvases, live by default). Also wanted: **explicit named relations** (depends on, implements, derived from, see also, cross-canvas) for software work, storable/followable/searchable without forcing a complex graph UI.
- **Operation feel:** file-explorer-like safety and operations (Nautilus/Nemo-like) combined with spatial organization.
- **Code organization goal:** source organized into simple, separated, regular pieces composed by **aggregation** — attributes, structure, actions/callbacks, representations — easy to extend.
- **Long-term dream:** build and organize this app inside the same system (dogfooding). Keep extension points, but do not block foundation work on full self-hosting.

## Non-goals (for early redesign steps)

- Implementing production code before the relevant design/plan is approved.
- Big-bang rewrite or deleting the old editor/library before migration seams exist.
- Full rich editors (image/EXIF/code), background process supervisor, or complete file operation semantics in the foundation.
- Full named-relation authoring/search UI in the foundation (keep contracts).
- Forcing graph-edge visualization as the default UX.
- Switching UI toolkit unless a later explicit decision is made.

## Design principles

1. **One mutation path:** all state changes go through commands/operations that can be validated, logged, persisted, and later undone/redone.
2. **Aggregation over fat entities:** compose objects from small attribute/structure/action/representation modules.
3. **References are first-class:** proxies/overlays/cross-location use are normal, not hacks.
4. **Local view state vs shared data:** position/representation/presentation can be local; data/linkage mutability is explicit.
5. **Representations are plugins/registrations:** core does not hardcode every file type or view.
6. **Strangler migration:** old and new systems coexist behind clear seams until parity is proven.
7. **Small verified steps:** every step has instructions, verification, and a checklist; no “do everything” step.

## Step map

| Step | Document | Purpose |
|---|---|---|
| 0 | `step-00-preparation.md` | Guardrails, inventory, branch/worktree/test baseline, glossary alignment |
| 1 | `step-01-core-contracts.md` | Identity, attributes, structure, references/proxies, serialization contracts |
| 2 | `step-02-command-control.md` | Unified command dispatcher, operation log, undo/redo seam, transactions |
| 3 | `step-03-representation-system.md` | Representation registry, view/action contracts, right-click/menus, extensibility |
| 4 | `step-04-canvas-overlay-model.md` | Canvas documents, portals, virtual-canvas overlays, read/write/copy/location rules |
| 5 | `step-05-infinite-canvas-renderer.md` | DPG drawlist canvas: world coords, pan/zoom, render, hit-test, selection, overlays |
| 6 | `step-06-persistence-migration.md` | Save/load formats, migration from `.canvas/canvas.json` concepts, compatibility |
| 7 | `step-07-feature-slices.md` | Incremental feature delivery: references, named relations, file-explorer ops, representations |
| 8 | `step-08-extensibility-dogfooding.md` | Plugin/extension points, developer workflow, organizing app artifacts in the system |
| 9 | `checklists.md` | Master checklists and definition of done across all steps |

## How to use these docs

1. Read this overview and the glossary in Step 0.
2. Execute steps in order unless a step explicitly states it can be parallelized after prerequisites.
3. For each step, complete every substep’s **Instructions** and **Verification** before moving on.
4. Do not implement production code during a documentation-only request. When implementation begins, follow project rules: TDD where applicable, small commits, `./tasks.sh test` (or agreed equivalents), and update state/log files.
5. Treat every checklist item as a gate: unchecked means not done.

## Open decisions (updated 2026-11-09)

- **New core namespace/package:** extract into a new package/namespace and keep the old app working; it may remain useful during migration. (Decision: **extract package/namespace, preserve old app**. Exact name still to pick during implementation planning — prefer a clear, separate namespace.)
- **New DPG shell location:** put the new shell under a **new package** (not tangled into the legacy `editor/window.py` path), with adapters to old core only where needed.
- **Persistence format/versioning:** use the **common/simple approach** for this project: **versioned JSON documents/sidecars** (human-readable, diffable, atomic writes), compatible in spirit with the existing `.canvas/` sidecar model where practical. Overlays/proxies/representation settings should be namespaced and versioned. Revisit SQLite/op-log/CRDT only if evidence demands it.
- **File-system mutation authorization:** enable file-system mutations explicitly and require an **unpleasant keyboard+mouse combination** (plus clear confirmation/policy where appropriate) so destructive/real move/copy/link actions are hard to trigger accidentally. Exact gesture/chord is a UI detail to finalize in implementation.
- **Undo/redo granularity (elaboration):**
  - **Local view state** = changes that affect only how something is shown in the current canvas/overlay (e.g. object position/layout, selected representation, presentation/size, collapsed/expanded local grouping, portal frame placement). These are normally safe to undo/redo as local history entries.
  - **Shared/source data** = changes that affect the underlying object or source (e.g. file contents, EXIF/metadata written to file, renamed path, moved/copied file, data edited with read-write enabled, named relation data stored as shared workspace data). These require explicit commands, stronger policy, and undo/redo only when the system can perform or compensate the effect safely.
  - **Recommended rule:** keep **one command history**, but each command declares scope (`view-local`, `shared-data`, `filesystem`, `external-side-effect`) and reversibility. View-local commands are freely undoable. Shared-data commands are undoable when a safe inverse exists. Filesystem/external commands may be undoable only with compensation (or may be non-undoable with clear confirmation); never pretend an irreversible action is undone. Local overlay layout changes must not silently become source-data mutations.

## Findings from old design docs (things to keep visible)

Source reviewed: `docs/superpowers/specs/2026-10-30-hypergraph-workbench-design.md`, `docs/superpowers-analysis.md`, and related container/group specs.

- **Stable identity & repair:** old design emphasized universal ids, derived ids for untouched entries, relative URIs, inode/fingerprint hints for rename relink, and never deleting unresolved references silently. Current code has partial identity/repair; the redesign should preserve these goals.
- **Human-readable sidecars / diffable storage:** old design chose folder sidecars (`.canvas/`) and plain text/JSON-friendly behavior; aligns with the chosen “common” JSON approach.
- **Listing rules:** include normal entries except `.canvas/`, show dotfiles hidden by default, do not follow symlinks, skip non-regular special files; reload/watcher behavior can remain incremental.
- **Representations concept existed:** old design had per-element representations and live data recipes (behaviour/source/parser), but stored recipes not live samples. New redesign generalizes this into extensible representations/actions; keep the “do not persist stale live samples” principle.
- **Boxes/groups/environments/perspectives:** old design had rich box semantics (frame/place/environment/pane setups). Current redesign keeps useful grouping/portal concepts but simplifies around file/filesystem-first scope and the new overlay model; do not lose the distinction between local view state and shared/default state.
- **Materialization (virtual -> real) / free elements:** old docs considered making virtual places real and handling free/virtual elements carefully. New model includes virtual notes, local grouping virtual-canvas, proxies, and explicit real-copy; filesystem materialization remains a later, carefully gated feature.
- **Concurrency/CRDT was deferred with direction:** every write as op, merge rules, op log/CRDT spike later. `merge.py` exists but is not wired. Redesign’s command system can become the place where op logging/merge is reconsidered, but do not add CRDT complexity to the foundation.
- **Plateau/ancestor relation loading:** current canvas/old design loaded relations from ancestor canvases up to a plateau. Decide during migration/slice design whether this remains, is simplified, or becomes an explicit relation-source model.
