# The library begins (step 33) — design

**In one sentence:** relations and groups move out of the editor's save file into a file of their own, kept by a new package that knows nothing of the editor.

**From the approved plan:** "(inside) relations and groups live in the library; the editor looks and works as before". "The library stores relations and groups as readable text." "The editor uses only four doors: get, find, change, watch." "When relations move to the library, the old save file is kept beside the new one." "A test makes sure that it never imports the editor."

## Who keeps what

| File in `.canvas/` | Kept by | Holds |
|---|---|---|
| `hypergraph.json` | library | what is joined: relations with their words, groups with their names, members and values; and what the joined things are called |
| `shell_canvas.json` | editor | cards, notes, links, portals; where relations and groups lie and how they look |

`hypergraph.json` has one line for each relation, group and thing, so that it can be read, compared in Git, and written by other programs:

```json
{
  "version": 1,
  "edges": [
    {"id": "relation:1f", "kind": "relation", "label": "implements", "joins": ["fs:app.py", "fs:plan.md"]},
    {"id": "group:7a", "kind": "group", "label": "Garden", "joins": ["note:1", "fs:a.txt"], "values": {"place": "Park"}}
  ],
  "things": [
    {"id": "fs:app.py", "kind": "file", "name": "app.py"},
    {"id": "link:9", "kind": "note", "name": "Idea", "canvas": "../design", "element": "note:4"}
  ]
}
```

A thing is known everywhere by its folder and its id there. For a link, `canvas` and `element` say where it really lives.

## The four doors

| Door | Use |
|---|---|
| `get(id)`, `edges()` | one relation, group or thing; all relations and groups |
| `find(thing, label, above)` | relations as sentences, also those from the folders above |
| `change(put, remove, things)` | everything in one step, or nothing with a reason |
| `watch()` | says whether somebody changed the file |

## Rules

- **Old canvases keep opening.** Nothing is rewritten by opening. The first save that moves relations keeps the old file as `shell_canvas.v4.json`.
- **A canvas without relations and groups** gets no second file and is saved as before.
- **An older version of the program refuses the new file** (version 5) instead of losing relations.
- **The library is written first, then the canvas.** If the program ends between the two, a new relation has no place yet and gets one; a removed one is gone. Both files stay under one lock.
- **A place without its relation is forgotten; a relation without a place gets one.** So a line written by another program shows up as an arrow.
- **A damaged `hypergraph.json`** does not hide the canvas. The cards are shown, the message says what is wrong, and the damaged file is kept under another name before anything is written.
- **What the library does not understand stays:** unknown kinds, unknown fields, relations that point at each other in a circle.

- **One thing is in one group.** The library refuses anything else, because an open group is a frame around its members. What somebody wrote by hand is repaired when it is shown.
- **A name in the library follows its thing:** it is written with the canvas, and also when a note is changed through a link.

## Approach

| Way | For | Against |
|---|---|---|
| **The library owns the file and the rules; the canvas keeps its working copy on the cards (chosen)** | the truth is outside the editor; undo, merging of windows and drawing stay as they are | the same fact is in memory twice while a window is open |
| Cards ask the library for every end and member | no working copy | about 150 places change at once, and nothing gets better for the user |
| One file for both, read by the library | no second file | the library would have to know the editor's format |

## Not in this step

Relations between two canvases (34), own kinds of arrows (35), the doors as commands (37), databases (48).
