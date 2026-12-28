# Flying through the whole hypergraph (step 49)

Design: `docs/design/slices/2026-12-28-flying-design.md`.

**Done:** `space.py` in the library arranges a hypergraph in space and can be used without the editor. `flight.py` holds the eye, the picture and what a click meets; `flight_dpg.py` its buttons, mouse and keys. The analysis and the arranging now look through the folders below in their own process, so a big tree of folders does not stop the window.

**Decisions:** no 3D library, because the picture is made of balls, lines and names, which the drawing area can do. A relation between two things is a line, any other has a knot of its own. Arranging begins from the last places and moves known things very little. No chance is left in it: the same hypergraph gets the same picture.

**Found on the way:** things lay too close together at first, so everything pushes three times as strongly now. The first view is fitted to the picture and not to a ball around everything.

**Checks:** 1500 things with 1499 relations are arranged in 1.6 s, and one picture is worked out in 7 ms. DearPyGUI itself needs about 44 ms for 2000 lines and 2000 balls.

## Summary

**Step 49 is done: press `3` and fly through your whole hypergraph.**

You see all relations of the canvas and of the folders below, also the arrows of UML diagrams and tests. What is joined lies close together.

1. **Turn it:** drag. The wheel comes nearer.
2. **Fly:** W A S D or the arrow keys; Q and E go down and up.
3. **Choose:** click a thing. All that is joined with it stays bright, with the words of its relations.
4. **Go there:** double-click it, or press Enter, and you are on its canvas, also in another folder.
5. **Find:** Ctrl+F, type a name, Enter. You fly there. Esc leads back.

The canvas menu can also open it in a new window. The button is called *3D*.

How I checked it: all 1797 tests pass, also with real mouse and keys in a real window, and I looked at the picture of all classes of this project.

Things to know:

- It shows up to 3000 things and relations together. Of more, those joined most are shown, and the line at the bottom says how many are left out.
- At this limit it draws about 20 pictures a second; with fewer it is much smoother.
