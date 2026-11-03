# Issue Backlog — Hypergraph Editor

One row per item. ID format: I<N>.

| ID | Title | Area | Now | Wanted | Source | Size | Priority |
|---|---|---|---|---|---|---|---|
| I1 | Open box does not work | Editor / action | Double-click (item handler) never fires; global double-click hits canvas, not node | Global double-click handler that hit-tests node rectangles | User + debug evidence | Small (handler wiring) | P0 |
| I2 | No visible toolbar / toolbox | Window layout | Buttons exist (Add Note, Add Box) but node editor draws over them (rect [0,0] fills); toolbar floats above content with no space reserved | A dedicated toolbar row (e.g. `dpg.child_window` or `group` before `add_node_editor`) that reserves space | User: "no toolbox" + layout probe | Small (layout fix) | P0 |
| I3 | Note text not editable | Note node | `_draw_node` adds `add_text()`; no input field; typing does nothing | `add_input_text` inside the note node; callback calls new `actions.edit_note`; saves through `save_canvas` | User: "note displays text when edited manually" + Gherkin scenario | Small (new action + test) | P0 |
| I4 | No property / inspector pane | UI / future pane | Nothing shows file info (kind, path, hidden) or box members | A right-side or bottom form showing selected element info and members; design doc needed | User request | Project (new pane) | P1 |
| I5 | Box relation point / connection | Graph layer (not M2) | Not implemented; no port UI | Relation endpoint rendered near a box; needs M3 design | User mention | Project (new feature) | P2 |
| I6 | Infinite pane / pan-zoom | Viewport / canvas | Canvas view is fixed; no zoom or pan controls | `dpg.set_viewport_resize_callback` or a custom zoom/pan mode; design doc needed | User: "pane should move as in infinity pane" | Project (new view mode) | P1 |

## Sync instructions (read in `tasks.sh`)

```
# From any repo copy (agent on m2-editor-polish, user on m2-canvas):
./tasks.sh sync-add    # once
./tasks.sh sync-up     # push your branch
./tasks.sh sync-down   # pull the other side (fast-forward only)
./tasks.sh sync-tree   # see branches
```

The hub (`hypergraph-sync.git`) lives at `~/00___Castle/07__WorkShops/hypergraph-sync.git` — outside both repos, so neither `.gitignore` can touch it.

## Work order (agreed with user)

1. You finish the Gherkin pass and write `TEST_REPORT.md`.
2. I fix P0 blockers (I1, I2, I3 + Add Box alias mapping) on `m2-editor-polish`.
3. You pull `m2-editor-polish` (or copy it into your folder) and retest.
4. I write design docs for P1 (I4 pane, I6 infinite pane); you confirm.
