# A group in its own window — 2026-12-28

**Asked:** finish step 17.

- A window can show the inside of one group: `Scene.focus`, `session.enter_group`, `--group ID` on the command line.
- New in the menu of a group: *Enter* and *Open in new window*.

**Checked beyond the tests:** 4,000 random rounds of 80 steps in two windows that also went in and out of groups and between canvas and graph. Both windows and the file agreed at the end.

**Found on the way**

- A new frame around the shown group was put into that same group, a circle that crashed the drawing. The random rounds found it; `test_no_circle` keeps it away.
- The window test clicked while the second window was still closing. It waits for that now.
