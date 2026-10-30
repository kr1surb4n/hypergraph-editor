# Hypergraph Workbench — Design

**Date:** 2026-10-30
**Status:** draft v2, pending user approval
**Repo:** `/home/kris/00___Castle/07__WorkShops/hypergraph`

---

## 1. Intent

A Python desktop workbench where the computer's filesystem appears as an infinite
canvas, so a person can place, shape and connect things until a system makes sense
to *them*. Abstractions stop being words and become objects with a position, a
shape and a behaviour, typed in by hand.

The split that keeps it honest: **the filesystem supplies the rules, the canvas
supplies the arrangement.** What exists is the world's business. Where it sits, how
big it is, and how it is drawn is ours.

The hypergraph is the semantic layer that arrives once binary relations are not
enough. The library is what the canvas's own needs distil into. Neither is the
root: the root is the **canvas document** for one folder.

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

1. **World** — what actually exists on disk under the plateau. Read-only in
   phases 1–2. The truth.
2. **Presentation** — where the user put things, how big, what shape, which
   renderer, boxes, notes. Owned by the canvas document.
3. **Graph** — relations, which are elements too, and later hyperedges and
   algorithms. Also owned by the canvas document.

A canvas is a projection of a world through a presentation, with a graph on top.
The game-like look, when it comes, is presentation policy only.

---

## 4. Vocabulary

- **Plateau** — the root folder of the whole world, `$HOME` by default. The prime
  canvas. Nothing above it is part of the world.
- **Canvas** — the document describing the contents of one place: either a folder
  (`.canvas/` inside it) or a box that was promoted to a place.
- **Element** — one thing on a canvas: a file, a folder, a note, a portal, a box,
  or a relation. Everything on a canvas is an element.
- **Box / group** — an element that contains other elements. A box is a node when
  it is collapsed; when it is open you see its contents inside its boundary. Boxes
  nest: a box in a box.
- **Frame vs place** — a frame is a box drawn on the current canvas. A place is a
  box that has its own canvas you can enter. A box can be switched between the two.
- **Portal** — an element that shows another element, by id, on a second canvas.
  The same thing seen from elsewhere, not a copy.
- **Relation** — an element with two or more members. Drawn as an arrow, stored
  like anything else.
- **Renderer** — a named plugin that draws an element. Chosen per element.
- **Environment** — the values a box (or a pane) provides to the elements inside
  it. Nested boxes are nested scopes.
- **Perspective / pane** — a region showing the same canvas in a different form
  (canvas, nested list, text, table), with its own box states.

---

## 5. Goals

- Open any folder and get a canvas whose nodes are its real entries.
- Place, resize, label and connect things by hand, freely, with no grid required.
- Box things: a box is a node when collapsed and a visible container when open,
  and boxes can nest.
- Let a box carry values for what it contains, so a box behaves like an
  environment (direnv/terminal is the reference).
- Turn a virtual box into a real folder when the user wants it to exist.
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
- Editing files through the canvas (phases 1–2). The canvas reads the world.

## 7. Anti-goals

- The editor reaching into library internals (the old prototype's `graph._graph`).
- A library method with no canvas action behind it.
- Any storage format that is not human-readable plain text.
- A mandatory grid, or a camera that follows an avatar.
- Duplicating world state into `.canvas/`.
- A box that silently loses members when they are dragged outside it.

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

- A **canvas** is bound to one folder. Its document lives at
  `<folder>/.canvas/canvas.json`.
- It contains: `version`, `canvas_id` (a uuid for this canvas), `elements`,
  `setups`, `settings`.
- A folder with no sidecar still gets a stable `canvas_id`:
  `uuid5(CANVAS_NAMESPACE, absolute folder path)`. Once a sidecar exists the
  stored id wins — which is what makes a copied tree a replica rather than a new
  world, and what lets two processes derive the same element ids before anything
  is written.
- There is one `elements` list. Relations and boxes are elements like any other.
- Element URIs are stored **relative to this document's folder**. The folder's
  absolute path is not written down; it is whichever folder the document was
  found in. That is what lets a tree be moved or copied with its canvases intact.
- `setups` holds named arrangements of panes — their forms, their sizes, and which
  boxes each one has open — so a workspace built for a problem travels with the
  folder instead of living on one machine.
- Nothing outside `.canvas/` is ever written in phases 1–2.

Two kinds of canvas share this format:

- **folder-backed** — its elements are derived from the directory listing and
  merged with what the user changed. This is every canvas that lives in a real
  folder.
- **group-backed (virtual)** — its elements are an explicit member list, with no
  folder behind it. This is the canvas inside a place that the user invented.

### 10.2 Elements

```
Element
  id         uuid, stable for the life of the element
  kind       file | folder | note | portal | box | relation | custom
  uri        path relative to the folder, or "free:<uuid>" / "portal:<uuid>"
  renderer   default form for this element
  representations  named forms it can take, e.g. ["metrics", "source"]
  presentation {x, y, w, h, z, style}
  box        box only: {mode: frame|place, canvas_id, representation: open|closed}
  members    box and relation only: list of element ids
  relation_kind  relation only: "calls", "reads", "contains", free string
  env        box only: values passed to what is inside (see 10.3)
  behaviour  optional recipe for producing live data (see 10.7)
  data       free-form dict for that kind
  target_id  portal only: id of the element this portal shows
  target_canvas  portal only: folder holding that element's canvas (a hint only)
  hidden     true when the user chose not to see this entry
  missing    true when the world object no longer exists
```

World-backed elements are derived from the directory listing and merged with what
the user changed. The directory listing is never copied into the document.

Merge precedence: a stored record wins over the derived default; `hidden` is
honoured even though the file exists; `missing` is recomputed from the disk on
every load. A portal always has its own `portal:<uuid>` identity and a separate
`target_id`, so it can never collide with the element it points at.

**The element is a record of dimensions, and `uri` is one of them.** It is not a
special case: `hidden`, `presentation`, `behaviour`, `env` and `target_id` are
dimensions in exactly the same sense. The id names the thing; the dimensions
describe it; the renderer chooses which dimensions to show. That is the original
"one node, many representations" idea applied to storage rather than display.

### 10.3 Boxes

A box is the abstraction move, and it is one concept with three looks:

| State | What you see |
|-------|--------------|
| closed frame | a node on the canvas |
| open frame | a bounded region with its members drawn inside |
| place | a node you can enter; inside is its own canvas |

- **Nesting.** A box's members may include other boxes: a box in a box. Opening
  one level leaves the outer boundary and its other contents in place.
- **Two levels of state, both real.** A box stores its default in
  `box.representation` (`open` or `closed`) and its nature in `box.mode` (`frame`
  or `place`); both persist. A pane also carries overrides,
  `pane.open = {box_id: open|closed}`, saved with that pane's setup. The same box
  can therefore be open in one pane and closed in another — one canvas, two
  readings of it. That is a feature, not an accident: two panes are two
  interpretations of the same material.
- **Keeping the two levels readable.** A box that is overridden shows a marker and
  a "make this the default" action. The stored default and the pane's choice never
  blur into each other.
- **Membership is explicit.** A box keeps `members` by id. Dragging a member
  outside the drawn boundary does not remove it; removing is a deliberate action.
- **Environment.** A box may carry `env`, a mapping of names to values. Values
  resolve from the innermost enclosing box outward, then the pane, then nothing.
  A `behaviour` or `data` string may reference them as `${name}`. This is the
  direnv/terminal idea: entering a place changes what the names mean.
- **Later: ports.** A box may declare inputs and outputs, and members may read
  them, so a box can *do* something to its contents. Not in v1; the `env` map is
  the seam it will grow from.
- **A group gets a canvas.** Every box may own a canvas. A frame simply does not
  use it yet; promoting a frame to a place gives it one. See 10.8 for turning it
  into a real folder.

### 10.4 Relations are elements

A relation is an element with `members` of length 2 or more:

```
Element(kind="relation", members=[a, b, ...], relation_kind="calls")
```

- Two members are drawn as an arrow. Three or more are drawn as spokes meeting at
  the relation's own position — because a relation is an element, it already has a
  place on the canvas to be its junction. A custom junction shape is a renderer
  choice, never a model change.
- A hyperedge is simply a relation element with more than two members — no second
  structure, no conversion step. This is the M4 bridge.
- Because a relation is an element, a relation can itself be a member of a box, or
  an endpoint of another relation. Edge-of-edge comes for free, which is exactly
  the hypergraph behaviour the project is after.
- Stored **once**, in the canvas where the user drew it. A canvas loads relations
  from its own document plus the chain of ancestor documents up to the plateau.
  It renders those whose members are all visible right now. Collapse hides an edge
  without deleting it; opening brings it back. No copies, ever.

Why not the lowest common ancestor: writing into folders the user never opened can
fail or litter the disk, and a free element has no path to take a common ancestor
of. Anchoring where it was drawn keeps every write inside a folder the user
actually opened.

### 10.5 Free elements and portals

Notes, comments and arbitrary data are **virtual**: no object on disk, a
`free:<uuid>` identity, stored in the `.canvas/` of the folder where they were
made. They are persistent, not ephemeral — only live samples are ephemeral
(10.7). Virtual and ephemeral are different things.

A note needs a universal id precisely because it has no path; the uuid is the only
thing that can identify it across canvases and across merges.

**Portals: the same element, seen elsewhere.** Any element — note, file, box,
relation — can be shown on another canvas through a portal: `kind="portal"`,
`target_id` = the original's id. The portal is not a copy. Edits made through it
land on the original and appear wherever else it is shown. `target_canvas` is
only a hint telling the editor where to find the document that holds the id; the
id stays the identity. If the target cannot be found, the portal keeps its last
known look, is marked unresolved, and deletes nothing.

### 10.6 Identity and repair

- Every element has a **universal id** (uuid). The URI is only its current
  address; the id is what relations, boxes and portals point at. Renaming or
  moving a file therefore never rewrites a membership or an edge.
- On disk the URI is relative to the owning canvas, so a moved tree keeps working.
  Absolute paths appear only as `target_canvas` hints for portals outside the tree.
- An entry the user has never touched has no stored record. Its id is *derived*:
  `uuid5(canvas_id, relative_path)`. Two processes looking at the same untouched
  file derive the same id, so they cannot create duplicates when they merge.
- The first time the user changes such an element, the derived id is written down
  together with `dev:ino`, kept only as a hint for matching after a rename.
- On load: a stored id wins for a known path; a missing path found again by inode
  is relinked; anything else is marked `missing` and kept, never deleted. A
  relation whose endpoint cannot be resolved is kept and marked unresolved.
- Copying a tree yields a **replica**: same ids, mergeable. An explicit *fork*
  action regenerates ids for people who want a variant instead.

### 10.7 Representations and live data

An element is one thing with one identity, but it can be shown in several forms.
A script that reports system parameters is, at once:

- a **world element** — the file on disk;
- a **metrics box** — a renderer that draws the latest sample;
- a **source view** — another renderer that draws the file's text;
- a **row** in a nested list.

All four are the same element. The user switches the form per element, and a pane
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

### 10.8 A virtual canvas can become real

A place may be materialized into a real folder. The rules, because this touches
the world:

- The user picks the folder; it must be empty or not yet exist.
- The place's canvas document moves into `<new folder>/.canvas/` and becomes
  folder-backed.
- Free members (notes) are written out as real files in the new folder. They stop
  being virtual; their ids are kept.
- World-backed members already inside the new folder are fine.
- World-backed members living elsewhere are **refused**, with the list shown. The
  only way through is an explicit, separate "move these into the folder" action,
  because moving files on disk is destructive and never implicit.
- The reverse (a real folder becoming virtual) is not offered. The files stay.

### 10.9 What the listing includes

- Every entry of the folder except `.canvas/` itself, which is never drawn.
- Dotfiles are shown but hidden by default behind a toggle.
- Symlinks appear as links and are not followed.
- Sockets, devices and other non-regular files are skipped.
- New entries appear on reload in M2, automatically once the watcher lands in M3.

### 10.10 The plateau

- `$HOME` by default, overridable by config. It is the root of the world and the
  prime canvas.
- The ancestor chain of a folder is that folder plus every ancestor up to the
  plateau **that has a `.canvas/`**; a folder without one contributes nothing and
  does not stop the walk, because the plateau already bounds it. A folder outside
  the plateau has an empty chain.
- A relation drawn on the plateau canvas is therefore visible everywhere below it;
  this is how a user gets a global statement without a global database.
- Nothing outside the plateau is ever touched.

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

## 12. Concurrency: conflict-free merges (deferred, with a direction)

The user needs several programs attached to the same object, and asked for
storage that allows *conflict-free resolution of parts of the graph*. That is a
**CRDT** (conflict-free replicated data type), and the SQLite extension in mind is
most likely `cr-sqlite`. Two consequences shape the design now, even though the
machinery arrives in phase 3:

1. **Every write is an operation** on a stable id, with an actor and a logical
   clock. All mutation goes through one `apply(op)` entry point, so the storage
   behind it can change without touching a single caller.
2. **Merge rules are fixed early:** last-writer-wins per presentation field, an
   observed-remove set for membership and relations, tombstones for deletion.
   Unknown fields and unknown ids survive a merge untouched.

Phase 1 stores plain state and applies the same `apply(op)` calls; phase 3 adds an
append-only op log next to `canvas.json` and a merge pass. Once merges work, no
single owning process is needed for correctness — several programs can hold the
document, write their own ops and merge. A watching daemon then becomes an
optimisation, not a requirement, which is a much better place to be than a daemon
that everything depends on.

`cr-sqlite` remains the candidate if SQL queries over the graph become the
bottleneck. It is spiked in phase 3 against a plain op log, and the decision is
made on evidence.

---

## 13. Milestones

Each milestone must pass its acceptance test before the next starts.

**M1 — Model, no UI.**
`Canvas`, `Element`, `open`, `close`, `save`, `load` as dataclasses plus pure
functions.
*Accept:* point at a temp directory; get one node per entry and one closed box per
subfolder; open a folder box, see its members in the parent's space; close it,
positions unchanged; a closed box is an element that can be the endpoint of a
relation; a box inside a box nests correctly; save and load round-trip with no
loss; a relation drawn on a parent canvas shows there and on any child canvas
where all its members are visible; renaming a file leaves every relation intact;
two processes on the same canvas derive the same id for an untouched file; a note keeps its id across
save and load; hide an entry and it stays hidden across reload.

**M2 — Canvas.**
DearPyGUI in a venv. Pan/zoom, draw nodes and arrows, drag, create note, boxes,
autosave.
*Accept:* open a real folder, drag a node, close, reopen, position is where it was;
box a selection, close and open it, members keep their positions.

**M3 — Store and conflict-free merges.**
Append-only op log + merge pass; spike `cr-sqlite` against it.
*Accept:* two processes edit the same canvas offline, merge, and lose no field and
create no duplicate; a deleted element stays deleted; two clients see each other
within a second once a watcher is added.

**M4 — Graph.**
N-ary relations with a junction renderer, relation-of-relation, HIF export/import,
algorithms behind simple verbs.
*Accept:* export a canvas to HIF, import it back, nothing lost; run one centrality
call without touching networkx in user code.

**M5 — Perspectives and environments.**
Per-element representations chosen by the user; pane forms: canvas, nested list,
text, table; box `env` resolved by scope.
*Accept:* one script element shown as a live metrics box and as source text; the
same canvas open as canvas and as nested list in two panes; an edit in one shows in
the other; one box open in the first pane and closed in the second, with each pane
showing the edges its own visibility implies; a `${name}` inside a box resolves to
that box's value.

**M6 — Materialization.**
Turn a virtual place into a real folder under the rules of 10.8.
*Accept:* a place holding two notes becomes a folder with two files; a place
holding an outside file is refused and says which file.

---

## 14. What is left to the builder

- Exact JSON field names and versioning scheme.
- The renderer plugin interface (signature, registration, defaults per kind).
- Node kinds for v1 beyond file, folder, note, portal, box, relation.
- Default layout for a folder with no `.canvas/`.
- Test file layout and fixtures.
- Packaging details (one `pyproject.toml` per package, or one root with two
  packages).
- Where the plateau is configured, and how a missing plateau canvas is created.
- The daemon's wire format, in phase 3.

## 15. Open questions for the user

None. The materialization rule in 10.8 was accepted. Awaiting approval of this
document before the implementation plan is written.
