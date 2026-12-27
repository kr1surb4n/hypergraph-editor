# Named relations — 2026-12-27

**Decided by the user:** B, a relation also shows in the folders below where it was written.

**Done**

1. Design: `docs/design/slices/2026-12-27-named-relations-design.md`.
2. A relation is a thing on the canvas with `ends`; saved once, in the section `relations`. The save version stays 4, because older programs of version 4 carry unknown sections along untouched.
3. Relations from above are worked out when a canvas opens and after every step. An end is known by folder and id; a link counts as its original.
4. Arrows with a word, a menu to follow them, a list with search, key R.
5. Selected cards are now remembered in the order they were chosen, because the first one is the subject.

**Own calls:** removing a card removes its relations (undo restores both); the first card is the subject, with arrows to all others; parents are read up to the home folder.

**Checked:** all tests, and pictures of the real window, also of the folder below.
