# List and table (step 12) — design

**In one sentence:** L shows the cards of this window as a list, T as a table that can be sorted; everything you do there happens on the same canvas.

## Approaches

| | Way | Result |
|---|---|---|
| chosen | Rows are one more way to lay out the same scene, drawn by our own drawing code | selection, menus, undo, search and sharing between windows work without a second version |
| – | The table widget of DearPyGUI | a second way to click, select and open menus; slow with thousands of files |

## Rules

- **List:** groups with their cards indented below them, then folders, files and notes by name, relations last.
- **Table:** one row per card, no nesting. A click on a column's title sorts by it, a second click turns it round. Empty cells always come last.
- Folded groups do not matter here, hidden cards stay hidden, and the window of a group lists only that group, as in the graph.
- A click chooses, Ctrl+click adds, Shift+click takes everything in between, Up and Down go to the next row. The wheel scrolls.
- Editing, renaming, relating, grouping, hiding and removing work. Moving, sizes, levels and folding belong to the canvas and are refused with a reason.
- A new note gets a free place below everything on the canvas.
- Double-click does what it does on the canvas, except that a group is entered.
- Size and date come from the disk and follow it. The sorting belongs to the window and is not saved.
- Not in this step: "as text", and columns of your own.
