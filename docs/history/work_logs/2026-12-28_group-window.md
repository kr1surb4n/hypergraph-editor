# A group in its own window — 2026-12-28

**Asked:** finish step 17.

- A window can show the inside of one group: `Scene.focus`, `session.enter_group`, `--group ID` on the command line.
- New in the menu of a group: *Enter* and *Open in new window*.

**Checked beyond the tests:** 4,000 random rounds of 80 steps in two windows that also went in and out of groups and between canvas and graph. Both windows and the file agreed at the end.

**Found on the way**

- A new frame around the shown group was put into that same group, a circle that crashed the drawing. The random rounds found it; `test_no_circle` keeps it away.
- The window test clicked while the second window was still closing. It waits for that now.

## Summary, 2026-12-28 01:37: Hypergraph: step 17, a group in its own window

Step 17 is done: right-click a group's frame, "Open in new window", and that window shows only what is inside the group.

cd /home/kris/00___Castle/70__WorkShops/hypergraph-v2 && ./tasks.sh run ~/some/folder

What works now:
- Folders, portals and groups all open in their own window. You dock them with your window manager.
- New cards you make in the group's window join the group and show up on the canvas in the other window.
- Folding or hiding the group on the canvas does not empty its window.
- "Enter" in the same menu shows the group in the window you are in. The trail at the top leads back.
- If the group is removed, its window shows what was around it and says so.

One difference to know: Ctrl+G on cards inside a group makes a group inside that group when you are in the group's window. On the normal canvas it still pulls the cards out into a new group beside it, as before.

All 745 tests pass and everything is committed. 4,000 random rounds with two windows going in and out of groups ended with both windows and the file agreeing. 46 of 74 features work now.

Next: select two cards, press Ctrl+G, right-click the frame, "Open in new window".
After that: step 12, list and table. Say "start step 12".
