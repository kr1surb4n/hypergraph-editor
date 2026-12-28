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
