# List and table — 2026-12-28

**Asked:** step 12.

- `rows.py` lays the same scene out as rows, so clicking, menus, undo, search and sharing between windows needed no second version.
- New: L and T, the buttons *List* and *Table*, `--list` and `--table` on the command line. C always leads to the canvas.
- The menu of an empty place offers every perspective, here and in a new window.

**Checked beyond the tests:** 2,500 random rounds of 80 steps in two windows that went through all four perspectives and in and out of groups. With 3,000 files the list draws in about 25 ms and the table in about 65 ms.

**Found on the way**

- The pictures showed cut-off dates and short notes that said the same in two columns. Both are fixed and tested.
- `test_exchange_through_the_menu` timed out once while the random rounds ran beside the window tests, and passed on its own. Run heavy checks after the window tests.

## Summary, 2026-12-28 01:47: Hypergraph: step 12, list and table

Step 12 is done: press L for a list, T for a table, C for the canvas.

cd /home/kris/00___Castle/70__WorkShops/hypergraph-v2 && ./tasks.sh run ~/some/folder

What works now:
- List: groups with their cards indented below them, then folders, files and notes by name, relations last.
- Table: name, kind, what it says, group, number of relations, size and date. Click a column title to sort, click again to turn it round.
- Shift+click takes everything in between, Up and Down go to the next row, the wheel scrolls.
- Notes, names, relations, groups, hiding and undo work there as on the canvas. A new note gets a free place below your cards.
- Right-click an empty place to open any of the four views in a new window beside this one.

Two things to know:
- Moving, sizes, levels and folding work only on the canvas; the line at the bottom says so.
- "As text" from your feature list is not built, so that feature is marked as partly done.

All 760 tests pass and everything is committed. One window test timed out once while I ran other heavy checks beside it; it passed alone and in the full run after that. 46 of 74 features work now, 7 more partly.

Next: open a folder you know, press T, and click "Changed" twice to see the newest files first.
After that: step 13, live cards (a script card that shows its latest output). Say "start step 13".
