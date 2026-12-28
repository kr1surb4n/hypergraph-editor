# Your own kinds of arrows (step 35)

Design: `docs/design/slices/2026-12-28-kinds-of-arrows-design.md`.

**Done:** the library keeps a section `kinds`. `kinds.py` finds those that hold in a folder and gives every relation its kind each time the canvas changes; nothing about it is saved with the relation. `flow.py` treats a filter from a kind like words on a pipe, so running, repeating and stopping needed no new rules. `drawing.py` draws broken lines, five heads and roles, and the sample in the dialog with the same code.

**Decided:** the word decides, not an id on each relation, so arrows that are there already follow at once. The command of a filter always shows on the arrow, because nothing may run unseen. What a program named never gets a filter.

**Checks:** 150 random steps in two open windows, after which both agree with the disk; the program of step 34 opens and saves the same files and keeps the kinds; pictures of all looks and of the dialog.

## Summary

**Step 35 is done: you can define your own kinds of arrows.** Restart the editor, then:

1. Right-click an arrow and choose *Kind of arrow…*.
2. Pick a line, an arrowhead and a colour. The sample at the bottom follows.
3. Press *Save*.

Every arrow with that word now looks like this: the ones already there, in all folders below, and in other open windows. To see all kinds or start a new one, right-click the empty canvas and choose *Kinds of arrows…*.

What a kind can have:

- **Line:** solid, dashed, dotted or thick
- **Head:** filled, open, hollow, diamond or none
- **Colour:** eight by name, or your own such as `#68a0f0`
- **Roles:** `part, whole` puts these words beside the two ends
- **Filter:** `| sort` makes the arrow a pipe that sorts what passes

The command of a filter always stands on the arrow (`sorted | sort`), so you see what will run. It runs only when you press *Run*.

*Remove this kind* gives the arrows their usual look back; the relations stay. Ctrl+Z works for all of it.

Three things to know:

- A kind belongs to its word, so the word of a kind cannot be changed. Make a new kind instead.
- Roles need room. Between cards that lie close together they are left out, but the menu of the arrow still shows them.
- An arrow to another canvas gets the look, but its filter does nothing there.

All 1368 tests pass, some of them in the real window. 200 dotted arrows take 11 milliseconds to prepare for drawing, 200 plain ones 5.

Everything is committed. 17 of 32 steps done. Step 36 lets you save your own views.

Next: say "start step 36".
