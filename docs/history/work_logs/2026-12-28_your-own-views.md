# Your own views (step 36)

Design: `docs/design/slices/2026-12-28-your-own-views-design.md`.

**Done:** `saved_views.py` holds what a view is, which cards fit it, and the file `.canvas/views.json`. The scene asks it in the two places where hidden cards are left out, so drawing, clicking, choosing and rows all agree. Commands work as if there was no view, so places stay right. The dialog for kinds and the one for views share `fields_dpg.py`.

**Found on the way:** undoing the new name of a view left the window with a name that did not exist; now it goes on without one. A note that is being written stays in sight even when its new words do not fit.

**Checks:** pictures of a view on the canvas, in the table and of the dialog; a window started with `--view`, once with a name that exists and once with one that does not; drawing 600 cards takes 1.9 to 3.1 ms with or without a view.

## Summary

**Step 36 is done: you can save your own views and open any folder with them.** Restart the editor, then:

1. Press **V** and choose *New view of what is shown…*.
2. Give it a name and choose what it shows.
3. Press *Save*. The window uses it at once.

To use a view later, press **V** and click it. *Everything* leaves it again.

What a view can say:

- **Form:** canvas, graph, list or table, with the way the table is sorted
- **Things:** which kinds, each with its own colour if you want
- **Names:** `*.py, plan` shows only what fits
- **Relations:** only the ones with certain words
- **Rows:** which columns the list and the table have, and how big their letters are

A view only changes what this window shows. Your cards stay where they are, and other windows do not notice. The line at the bottom says which view you see and how much it leaves out, for example `3 not in this view`.

Two more ways to use it:

- **Another folder:** the view stays when you go into another folder. Or right-click a folder and choose *Open with a view…* for a new window.
- **Try** in the dialog shows a view without saving it.

Three things to know:

- A new view can be used in every folder. Take the tick away to keep it in this folder and the ones below.
- If you make a card that does not fit the view, you cannot see it. The line at the bottom tells you.
- Letter sizes are for the list and the table. On the canvas, use Ctrl + and Ctrl − as before.

Not there yet: a view cannot choose what cards say on the canvas, and views written in Python are not possible.

All 1395 tests pass, some of them in the real window. With 600 cards, a view adds about 1 millisecond to each drawing.

Everything is committed. 18 of 32 steps done. Step 37 connects the hypergraph library to cards and canvases, and is the last one of this stage.

Next: say "start step 37".
