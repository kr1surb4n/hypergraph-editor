# Several windows on one canvas — 2026-12-28

**Asked:** step 15.

- `sharing.py` merges three versions: what the window last agreed on, its own, and the one on disk. The clocks of the first attempt's `merge.py` were not needed.
- Saving takes a lock on the `.canvas` folder, merges, then writes. Notes changed through a link use the same lock.
- Undo changes only the fields its step changed. Before, it put the whole card back, which would have undone the other window's work.
- New: *Graph in a new window* and `--graph` on the command line.

**Checked beyond the tests:** 4,000 random rounds of 80 steps each in two windows ended with both windows and the file agreeing. Four programs saving 20 times each at the same moment lost nothing.

**Found on the way**

- The first random rounds showed that two windows could disagree about the order of names in a group (not visible).
- Places the program gives to new files must not count as changes, or an untouched window would move files that were arranged in another.
- Words typed into a note that another window removes meanwhile would have been lost. They go into a new note now.

## Summary, 2026-12-28 01:21: Hypergraph: step 15, several windows on one canvas

Step 15 is done: canvas and graph of the same folder now work side by side. Right-click an empty place, "Graph in a new window", and dock the two.

cd /home/kris/00___Castle/70__WorkShops/hypergraph-v2 && ./tasks.sh run ~/some/folder

What works now:
- What you do in one window shows in the other within about a second.
- Both windows can change the same card: one moves a note while the other rewrites it, and both changes stay.
- Ctrl+Z takes back only what you did in that window.
- Selection, zoom and unlocked files belong to each window.

When both change the same thing at the same moment:
- The last window to save wins.
- If it was text, the other version is kept as a file in .canvas, and the line at the bottom says so.
- What one window removed while the other was changing it stays.

One limit: if you make a note in window A, edit it in window B, and then press Ctrl+Z in A until the note is gone, the edit from B goes with it.

All 732 tests pass and everything is committed. I also let two windows do random things to one canvas in several thousand rounds: with the final version, both windows and the saved file always agreed. Four programs saving at the same moment lost nothing. 45 of 74 features work now.

Next: open the graph beside the canvas and relate two cards with R. To go on, say "finish step 17" for a group in its own window, which is the last missing part of your idea.
