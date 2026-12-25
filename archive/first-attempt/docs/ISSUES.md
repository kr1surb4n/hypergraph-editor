# Issue Backlog — Hypergraph Editor

One row per item. ID format: I<N>.

| ID | Title | Area | Now | Wanted | Source | Size | Priority |
|---|---|---|---|---|---|---|---|
| I0 | Add Box does not group selected nodes | Editor / action | Fix applied: `dpg.get_item_alias()` resolves internal node IDs to string tags before `_STATE["nodes"]` lookup. | Same; awaiting user verification on Gherkin pass. | User + debug evidence | Small (alias mapping) | P0 |
| I1 | Open box does not work | Editor / action | Fix applied: global `add_mouse_double_click_handler` with node rect hit-test. | Same; awaiting user verification on Gherkin pass. | User + debug evidence | Small (handler wiring) | P0 |
| I2 | No visible toolbar / toolbox | Window layout | Fix applied: `dpg.set_primary_window` + `dpg.set_item_pos` ensure toolbar row reserves space; node editor uses `pos=[0, toolbar_h]`. | Same; user retests after merge. | User: "no toolbox" + layout probe | Small (layout fix) | P0 |
| I3 | Note text not editable | Note node | Fix applied: `add_input_text` inside note node + new `actions.edit_note` unit test. | Same; user retests after merge. | User: "note displays text when edited manually" + Gherkin | Small (new action + test) | P0 |
| I4 | No property / inspector pane | UI / future pane | Not started. | A right-side or bottom form showing selected element info and members; design doc needed. | User request | Project (new pane) | P1 |
| I5 | Box relation point / connection | Graph layer (not M2) | Not implemented; no port UI | Relation endpoint rendered near a box; needs M3 design. | User mention | Project (new feature) | P2 |
| I6 | Infinite pane / pan-zoom | Viewport / canvas | Not started. | `dpg.set_viewport_resize_callback` or a custom zoom/pan mode; design doc needed. | User: "pane should move as in infinity pane" | Project (new view mode) | P1 |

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
2. I fix P0 blockers (I0 Add Box alias mapping, I1 double-click, I2 toolbar, I3 note edit) on `m2-editor-polish`.
3. You pull `m2-editor-polish` (or copy it into your folder) and retest.
4. I write design docs for P1 (I4 pane, I6 infinite pane); you confirm.