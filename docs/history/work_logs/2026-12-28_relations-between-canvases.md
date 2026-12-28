# Relations between two canvases (step 34)

Design: `docs/design/slices/2026-12-28-relations-between-canvases-design.md`.

**Done:** the library of the shared folder keeps one relation with `far:` entries for what lies on other canvases. `across.py` finds that folder, makes and changes the relation as a step that undo knows, and keeps what waits in a small file in the runtime folder, so that other windows know it. `inherited_relations` turns every relation that is only half here into a tag and finds a free place for it.

**Found on the way:** an old message hid the line about what waits; tags left of the first card were outside the window; finding places for 100 tags took 127 ms per step, and 29 ms since the answers are remembered. Tests have a home and a runtime folder of their own now.

**Checks:** 120 random steps in three open windows, after which all agree with the disk; the program of step 33 opens and saves such folders without losing the relations; the new window tests three times at once.

## Summary

**Step 34 is done: you can relate things on two canvases.** Restart the editor, then:

1. Click a card and press **R**. The line at the bottom says that it waits.
2. Go to the other canvas: through a folder, a link or a portal, or in another open window.
3. Click the other card, press **R** again and type the word.

Each canvas now shows its half as a small tag beside the card:

- `→ implements · design/plan.md` when the relation starts here
- `← implements · src/app.py` when it starts there

What you can do with it:

- **Click the tag** to go to the other thing.
- **Right-click the tag** to change the words, turn it around or remove it. This works from both sides, and Ctrl+Z takes it back.
- **Esc** stops the waiting, in every window. It also ends by itself after half an hour.
- **In an open portal**, right-click a thing inside to relate it.
- **Rename a file or rewrite a note** while its canvas is open, and the tag on the other side follows.

The relation is stored once, in the nearest folder around both canvases. If there is none you can write in, it goes to your home folder.

One thing differs from the plan: you press R for the second card too, a click alone is not enough. Otherwise a double-click into a folder would count as your answer.

Three things to know:

- R with only one card chosen used to show a hint. Now it starts the waiting.
- Relations written in a folder above now show their half as a tag too, when their other end is on another canvas.
- If you take a card off its canvas, the tag on the other side usually stays, and says so when you click it.

Not there yet: pipes between canvases, and tags in the graph, the list and the table. The *Relations* list has them all. A tag also does not follow a file that moves to another folder.

All 1342 tests pass, some of them with two real windows. 100 tags on a canvas of 600 cards make a move take 29 milliseconds instead of 4.

Everything is committed. 16 of 32 steps done. Step 35 lets you define your own kinds of arrows.

Next: say "start step 35".
