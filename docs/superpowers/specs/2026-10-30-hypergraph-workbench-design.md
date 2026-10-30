# Hypergraph Workbench — Design

**Date:** 2026-10-30
**Status:** draft, pending builder check and user approval
**Repo:** `/home/kris/00___Castle/07__WorkShops/hypergraph`

---

## 1. Intent

A Python desktop workbench where the computer's filesystem appears as an infinite
canvas, so a person can place, shape and connect things until a system makes sense
to *them*. Abstractions stop being words and become objects with a position, a
shape and a behaviour, typed in by hand.

The hypergraph is the semantic layer that arrives once binary relations are not
enough. The library is what the canvas's own needs distil into. Neither is the
root: the root is the **project document** for one folder.

Why now: existing hypergraph tooling forces graph-theory vocabulary (incidence
matrices, stars, duals) before a user can insert a relation. The bet here is that
people understand places and objects first, and that a graph which grows out of a
canvas they arranged themselves is legible in a way a research API is not.

---

## 2. The three parts

| Part | Folder | Job |
|------|--------|-----|
| Library | `hypergraph-easy-library/` | Dependency-free model, storage, and later the graph layer. No UI imports. |
| Editor | `editor/` | The infinite canvas workbench. First consumer of the library. |
| Store | inside the library | `.canvas/` sidecars in the folder being viewed. |

One repo, two Python packages: `hypergraph_easy` and `hypergraph_editor`.
The editor depends on the library; the library never imports the editor.

---

## 3. The three layers

1. **World** — what actually exists on disk. Read-only in phases 1–2. The truth.
2. **Presentation** — where the user put things, how big, what shape, which
   renderer, notes, free elements. Owned by the project document.
3. **Graph** — relations now, hyperedges and algorithms later. Also owned by the
   project document.

A canvas is a projection of a world through a presentation, with a graph on top.
The game-like look, when it comes, is presentation policy only.

---

## 4. Vocabulary

- **Canvas / place** — the project document for one folder.
- **Element** — one thing on a canvas. Either world-backed (file, folder) or free
  (note, comment, arbitrary data).
- **Group** — a folder element that is expanded. Expanding draws that folder's own
  canvas inside the parent's coordinate space.
- **Portal** — an element that references a URI living in another canvas, so a
  remote thing can be seen and connected without navigating there.
- **Relation** — a directed link with a `kind`, between two element URIs.
- **Renderer** — a named plugin that draws an element. Chosen per element by the
  user.
- **Perspective / pane** — a region showing the same project in a different form
  (canvas, nested list, text, table).

---

## 5. Goals

- Open any folder and get a canvas whose nodes are its real entries.
- Place, resize, label and connect things by hand, freely, with no grid required.
- Expand a folder node into a group drawn from that folder's own canvas; collapse
  it back to where it was.
- Add free elements that belong to no folder and never touch the graph.
- Show one element in several forms — a live metrics box, the script behind it, a
  list row — without duplicating the element or its position.
- Store everything the user added as plain text inside `.canvas/`, so a folder
  carries its canvas when moved and so changes are diffable.
- Keep the model runnable and testable with no UI.
- Grow the library from the verbs the canvas actually performs.

## 6. Non-goals

- Security, sandboxing, untrusted content. Node types may call the OS freely.
- Multi-user collaboration, cloud sync, accounts.
- Non-Linux platforms for now.
- Performance beyond a few thousand elements per canvas.
- Visual polish, themes, game mechanics.
- Editing files through the canvas (phase 1–2). The canvas reads the world.

## 7. Anti-goals

- The editor reaching into library internals (the old prototype's `graph._graph`).
- A library method with no canvas action behind it.
- Any storage format that is not human-readable plain text.
- A mandatory grid, or a camera that follows an avatar.
- Duplicating world state into `.canvas/`.

---

## 8. Constraints

- Python 3.13 on Linux. System Python is externally managed; everything runs in a
  venv.
- DearPyGUI 2.3.1 verified working in a venv on this machine. The 2.x API is the
  classic one, minus `viewport_handler` (the old prototype's bug).
- No secrets, no generated artifacts in git.
- Tests with `pytest`.

---

## 9. Approaches considered

### 9.1 How the library gets built

- **A. Editor-first, library extracted.** The canvas is the spec; each verb it
  performs becomes a method; after the verbs survive real use they move into the
  library. Fast, always demoable, vocabulary proven by use. Risk: UI-flavoured
  names.
- **B. Library-first.** Clean names and headless tests sooner, but names are
  invented for users who do not exist yet. This is how the previous prototype
  ended with an editor reaching into internals.
- **C. Contract-first, parallel.** Fix the document model as a schema, build both
  against it.

**Picked: A, with C's one good habit** — the model module is written as if it were
already the library, dependency-free, so the canvas and the future graph layer are
peers rather than parent and child.

### 9.2 Where the store lives

- **Folder sidecar** (`.canvas/` inside the viewed folder).
- SQLite database.
- Append-only event log.

**Picked: folder sidecar.** It matches "a folder is a canvas", survives moving and
copying, and is diffable in git. SQLite and an event log stay candidates for the
concurrency phase; SQLite in particular is a single file that several processes can
open, with WAL and a busy timeout. That decision is deferred to phase 3 and must be
settled by a spike, not by argument.

---

## 10. The model

### 10.1 Documents

- A **project** is bound to one folder. Its document lives at
  `<folder>/.canvas/canvas.json`.
- It contains: `version`, `elements`, `relations`, `setups`, `settings`.
- Element URIs are stored **relative to this document's folder**. The folder's
  absolute path is not written down; it is whichever folder the document was
  found in. That is what lets a tree be moved or copied with its canvases intact.
- `setups` holds named arrangements of panes, so a workspace built for a problem
  travels with the folder instead of living on one machine.
- Nothing outside `.canvas/` is ever written in phases 1–2.

### 10.2 Elements

```
Element
  uri        path relative to the folder, or "free:<uuid>" / "portal:<uuid>"
  kind       "file" | "folder" | "note" | "portal" | "group" | custom
  renderer   name of the plugin that draws it (default per kind)
  presentation {x, y, w, h, z, style}
  hidden     true when the user chose not to see this entry
  representations  named forms it can take, e.g. ["metrics", "source"]
  behaviour  optional recipe for producing live data (see 10.8)
  data       free-form dict for that kind
  target     portals only: URI of the referenced thing, relative or absolute
  missing    true when the world object no longer exists
```

World-backed elements are derived from the directory listing and merged with what
the user changed. The directory listing is never copied into the document.

Merge precedence: a stored record wins over the derived default; `hidden` is
honoured even though the file exists; `missing` is recomputed from the disk on
every load. A portal always has its own `portal:<uuid>` identity and a separate
`target`, so it can never collide with the element it points at.

### 10.3 Relations

```
Relation
  id       uuid
  from     uri
  to       uri
  kind     free string, e.g. "calls", "contains", "reads"
  data     free-form dict
  anchor   uri of the canvas that owns this relation
```

A relation is stored **once**, in the canvas where the user drew it. A canvas
loads relations from its own document plus the chain of ancestor documents,
stopping at the first ancestor that has no `.canvas/`. It renders those whose two
endpoints are both visible right now. Collapse hides edges without deleting them;
expansion brings them back. No copies, ever.

Why not the lowest common ancestor: writing into folders the user never opened can
fail or litter the disk, and free elements have no path at all. Anchoring where it
was drawn keeps every write inside a folder the user actually opened, and the
ancestor chain gives the same visibility for free.

### 10.4 Groups and expansion

- Expanding a folder element replaces the node with the child folder's canvas.
- The child's own coordinates are used, translated so the group node's top-left
  becomes the child origin. Positions survive collapse.
- Expansion is **view state** and is per pane. Elements are never copied.
- A hand-made group is an element with an explicit `members` list, chosen by the
  user, independent of the filesystem.
- A group may later be treated as a hyperedge whose members are its visible
  children. This is the M4 bridge.

### 10.5 Free elements

Notes, comments and arbitrary data live in `.canvas/` with `free:` URIs and no
world backing. They can be connected like anything else, but the graph layer never
requires them.

### 10.6 Identity and repair

- The absolute path is the identity at runtime, as agreed.
- On disk it is stored relative to the owning canvas, so a moved tree keeps
  working. Absolute paths appear only for portals that point outside the tree.
- When an entry is first seen, `dev:ino` is recorded beside it.
- On load: if a path is gone but a recorded inode is found at one new path, the
  element and its relations are relinked. A relation whose endpoint cannot be
  resolved is kept and marked unresolved, never deleted.
- A copy is a new identity. That is correct behaviour.

### 10.7 Representations and live data

An element is one thing with one identity, but it can be shown in several forms.
A script that reports system parameters is, at once:

- a **world element** — the file on disk;
- a **metrics box** — a renderer that draws the latest sample;
- a **source view** — another renderer that draws the file's text;
- a **row** in a nested list.

All four are the same `uri`. The user switches the form per element, and a pane
may pin one form for everything it shows.

Each form is a named renderer. The element keeps an ordered list and a default:
`representations: ["metrics", "source"]`, `renderer: "metrics"`.

Live values are **not stored**. `.canvas/` keeps only the recipe:

```
behaviour
  source     "file:<uri>" or "cmd:<string>"
  every      seconds; 0 = manual refresh
  parser     "json" | "lines" | "text"
  map        optional: how to turn the output into the fields a renderer draws
```

The sample lives in memory only. On disk it would be stale the moment it was
written and would turn every diff into noise. A renderer that needs no behaviour
— a note, a folder — simply has none.

This is the original thesis arriving in the model: one node, several layers of
meaning, expressed here as one element, several forms.

### 10.8 What the listing includes

- Every entry of the folder except `.canvas/` itself, which is never drawn.
- Dotfiles are shown but hidden by default behind a toggle.
- Symlinks appear as links and are not followed.
- Sockets, devices and other non-regular files are skipped.
- New entries appear on reload in M2, automatically once the watcher lands in M3.

---

## 11. Storage format

- `<folder>/.canvas/canvas.json` — pretty-printed, sorted keys, one record per
  element, so `git diff` reads like a change log.
- One file to start; split into one file per element only if diffs get noisy.
- Loading a folder with no `.canvas/` produces a default layout in memory and
  writes nothing. The first real change creates `.canvas/`.
- Autosave: every change is written after a short debounce. No separate save
  button for the canvas.
- Undo is a stack of recent document snapshots (M2). Cheap at this size, and it
  needs no event-sourcing.
- Unknown keys are preserved on load/save so older files do not lose data.

---

## 12. Concurrency (deferred, with a direction)

The user needs several programs attached to the same object. Plain files cannot do
that safely. The direction is **one owning process**: a small local service that
holds the open project, watches `.canvas/`, writes atomically, and serves clients
over a unix socket. SQLite WAL is the fallback if querying becomes the bottleneck.
This is **not built** in phases 1–2; it is spiked in phase 3 with two clients
editing the same note.

---

## 13. Milestones

Each milestone must pass its acceptance test before the next starts.

**M1 — Model, no UI.**
`Project`, `Element`, `Relation`, `expand`, `collapse`, `save`, `load` as
dataclasses plus pure functions.
*Accept:* point at a temp directory; get one node per entry and one collapsed group
per subfolder; expand a folder, see its children in the parent's space; collapse,
positions unchanged; save and load round-trip with no loss; a relation stored at
the canvas where it was drawn renders on both parents; hide an entry and it stays
hidden across reload; rename a file and see it relinked.

**M2 — Canvas.**
DearPyGUI in a venv. Pan/zoom, draw nodes and arrows, drag, create note, autosave.
*Accept:* open a real folder, drag a node, close, reopen, position is where it was.

**M3 — Store and concurrency.**
Spike daemon vs SQLite; pick with evidence; two clients, one object.
*Accept:* two processes see each other's edit within a second; no lost write.

**M4 — Graph.**
Hypergraph layer: groups as hyperedges, n-ary membership, HIF export/import,
algorithms behind simple verbs.
*Accept:* export a canvas to HIF, import it back, nothing lost; run one centrality
call without touching networkx in user code.

**M5 — Perspectives.**
Per-element representations chosen by the user; pane forms: canvas, nested list,
text, table.
*Accept:* one script element shown as a live metrics box and as source text; the
same project open as canvas and as nested list in two panes; an edit in one shows
in the other.

---

## 14. What is left to the builder

- Exact JSON field names and versioning scheme.
- The renderer plugin interface (signature, registration, defaults per kind).
- Node kinds for v1 beyond file, folder, note, portal.
- Default layout for a folder with no `.canvas/`.
- Test file layout and fixtures.
- Packaging details (one `pyproject.toml` per package, or one root with two
  packages).
- The daemon's wire format, in phase 3.

## 15. Open questions for the user

- "Config-free resolutions" — what was meant, and which SQLite extension was in
  mind. Not needed for M1–M2.
- Does a hand-made group get its own canvas (a virtual place with no folder behind
  it), or is it a frame drawn on the current canvas?
