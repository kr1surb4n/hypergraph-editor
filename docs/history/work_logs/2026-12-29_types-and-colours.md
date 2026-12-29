# Types of files and colours of cards (step 54)

Design: `docs/design/slices/2026-12-29-types-and-colours-design.md`.

**Done:** `file_types.py` says the type by the name of the file, without opening it. The colour of a card is saved with the canvas and goes before the colour that a view gives to its kind.

**Decisions:** arrows are left out, because their colour belongs to their kind. The type is written beside the name when the card shows contents, and below it otherwise.

**Found on the way:** with one more list the card menu was higher than the window, and its last entries were out of sight. The lists for colour, letters and level now stay closed until somebody opens them.

**On the side:** the quick tests now run in five groups side by side, as the window tests do.

**Checks:** all tests; a picture with 14 types and four notes.

## Summary

**Step 54 is done: every file shows its type, and every card can have its own colour.**

- A coloured edge and a word say what a file is: *Python*, *C header*, *Video*, *Database* and about 40 more. The list and the table say it too, in the column *Kind*.
- Right-click a note or any other card → *Colour*. With several cards chosen it is for all of them.

Next: right-click a note and give it a colour.
