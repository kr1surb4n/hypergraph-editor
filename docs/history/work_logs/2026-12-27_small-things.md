# Four small things — 2026-12-27

**Asked:** the four things missed most in daily use.

1. Rectangle: Shift+drag chooses, Ctrl+drag from an empty place adds. A plain drag still moves the view.
2. Groups: *Take out of …* moves a card beside the frame, one group further out; *Put into …* adds cards. Ctrl+Shift+G does the opposite of Ctrl+G.
3. Find (Ctrl+F): names, and all words of notes. A card in a folded group leads to the group.
4. Open (Ctrl+O): another folder, with a new trail.

The window tests now run in eighteen groups; a full run takes about eleven seconds.

## Summary, 2026-12-27 23:24: Hypergraph: .canvas folders are ignored by git

Git now ignores every .canvas folder in hypergraph-v2, at any depth. Committed as 6d7011d, and nothing is left uncommitted.

- Your arrangements in tests/.canvas and tests/unit/.canvas are still on disk and still work.
- Ignored also means not backed up by git: if you delete a .canvas folder, git cannot bring that arrangement back.
- Two old .canvas files in archive/first-attempt stay in git, because the first attempt's tests use them.

Next: say "start step 9" and I begin with moving and deleting real files, with the lock on each card.

## Summary, 2026-12-27 23:53: Hypergraph: the four small things are built

All four small things work. Try them:

cd /home/kris/00___Castle/70__WorkShops/hypergraph-v2 && ./tasks.sh run ~/some/folder

1. Rectangle: hold Shift and drag. Everything the rectangle touches gets selected. A drag without Shift still moves the view.
2. Groups: right-click a card in a group, "Take out of ...". It moves beside the frame. To put one in: select the group and the card, right-click, "Put into ...".
3. Find: press Ctrl+F, type part of a name, press Enter. Notes are also found by the words inside them.
4. Open: press Ctrl+O, or the Open button. Type a path, browse, or click a folder from the list.

Good to know:
- An open group is selected by the rectangle only when the whole frame is inside it.
- Ctrl+Shift+G does the opposite of Ctrl+G: it takes cards out, or removes a group's frame.
- Find looks only in the folder that is open, not in the folders below.
- Opening another folder clears the undo history, as leaving a canvas always does.

All 620 tests pass and everything is committed, one commit per feature. 40 of 72 features work now. The list grew by two, because Find and Open were not in the old plans.

Next: use it on a real folder for a day and write down what annoys you. If you'd rather go on now, say "start step 11" for the graph view.
