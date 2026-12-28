# Flying through the whole hypergraph (step 49)

**Goal:** see at once what is joined with what, over all folders, and fly through it.

**Opening:** the button *3D*, the key `3`, the canvas menu (also *in a new window*), or `--3d` when starting. The same key or Esc leads back.

**What is shown:** all relations and groups of this canvas (saved or not, also arrows from code) and of the folders below, the same as in the analysis. Each thing is a ball in the colour of its kind. A relation between two things is a line. One that joins more, or that is joined itself, has a small knot of its own with a line to each end. Groups are knots in yellow. What is far away is smaller and paler.

**Moving:**

- drag: turn everything; middle button: push it sideways; wheel: nearer and farther;
- W A S D or the arrow keys: fly; Q and E: down and up; Home: see everything;
- click: choose a thing, and all that is joined with it stays bright; double click: go to its canvas;
- Ctrl+F: find a thing and fly to it.

**Arranging:** what is joined pulls, everything else pushes. This is worked out by another process, so the window never waits, and begins from the last places, so things stay where they were when something changes. The same hypergraph always gets the same picture.

**Limits:** up to 3000 things and relations together. Beyond that those joined most are shown, and the line at the bottom says how many are left out.

**Where:** `hypergraph_library/space.py` arranges (usable without the editor); `flight.py` knows camera, picking and drawing, without a window; the adapter only passes on mouse and keys.
