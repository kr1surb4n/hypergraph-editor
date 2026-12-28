# The library as commands, and changes that go back (step 37)

Design: `docs/design/slices/2026-12-28-library-as-commands-design.md`.

**Done:** `lines.py`, `changing.py` and `__main__.py` in the library; the reader of lines moved there from the editor, so both understand the same. `sending.py` in the editor compares the canvas before and after each step, so every way of changing something is noticed in one place, also undo. The runner can send words of the window to the readers of a card.

**Found on the way:** a folder that watches itself would have copied its copies forever; the library marks them now. A relation whose ends changed their order did not follow while a program went on; now it does.

**Changed on purpose:** a group in the middle of a flow no longer passes on what arrives (`test_a_group_as_a_sender`), as the approved plan says.

**Checks:** 11 random runs with real programs, both sides changed at once (one mismatch, seed 1: the script had undone the picture itself; the same seed agreed once it could not); the program of step 36 opens and saves a canvas with waiting changes and loses nothing; pictures of the window.

## Summary

**Step 37 is done: you can show the relations of another folder on your canvas, live, and change them from there.** Restart the editor, then:

1. Right-click a folder or a portal that has relations inside.
2. Choose **Show its relations here, live**.
3. Two commands and a group appear and start running. The cards arrive in the group.

What you change in the group is changed in that folder too:

- the word of a relation, or its direction
- a relation you remove
- a new relation between two cards of the group (choose both, press **R**)
- Ctrl+Z, which sends the old state back

Removing a *card* only takes it out of this view.

If the title of the group says `1 change waits`, the other side has not taken it over yet. It is saved and goes out with the next *Run*. *Forget my changes* gives it up.

There is also a new command, `hypergraph`, for every script and command on a canvas. Try this one in a command card: `hypergraph find --words`. It lists the relations of the folder as sentences.

Things to know:

- **Changed from before:** a group in the middle, `program | group | program`, used to pass on everything that arrived. Now it passes on only what you change.
- After you open a canvas nothing runs. Right-click one of the commands → *Run 3 connected cards*.
- Files and notes are renamed in their own folder, not in the group.
- Not there yet: a portal in the middle of a pipe does not send changes back, and new things cannot be made through a group.

All 1427 tests pass, some of them in the real window. I also changed both sides at random while everything ran, 68 to 105 steps in each of 11 runs. Ten ended with both sides the same. In the other, my test script had undone the live picture itself; repeated without that, it agreed too.

Everything is committed. 19 of 32 steps done, and the library stage is complete. Step 38 starts the software stage. It works inside the program, so you will not see anything new until step 39, which opens HTML, YAML and JSON as lists in lists.

Next: say "start step 38".
