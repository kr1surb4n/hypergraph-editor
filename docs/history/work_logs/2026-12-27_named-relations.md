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

## Summary, 2026-12-27 23:08: Hypergraph: named relations with arrows are built (option B)

Try the arrows:

cd /home/kris/00___Castle/70__WorkShops/hypergraph-v2 && ./tasks.sh run ~/some/folder

1. Click a card, then Ctrl+click another. The first card is the subject.
2. Press R.
3. Type a word and press Enter, or click a suggested one such as "implements".

What works now:
- Arrows with a word on them, between two or more cards. Drag the word to bend the arrow, double-click it to change it.
- Your choice B: a relation also shows in the folders below when all its cards are there. It is paler and says "from project". You can only change it where it was written; its right-click menu takes you there.
- The Relations button lists every relation. Type to search, click to go there.
- Right-click a word to go to one of its cards, turn the arrow around, hide it or remove it.

Three things I decided:
- Removing a card also removes its relations. Undo brings both back.
- With three or more cards, arrows go from the first card to all the others.
- The program looks for relations in the folders above, up to your home folder.

Two limits:
- When cards almost touch, only the word is visible. Move them apart to see the arrow.
- To relate things in another folder, first bring them here: open the folder as a portal, right-click the thing, "Use on this canvas".

All 535 tests pass and everything is committed. The guide with a picture is in docs/USING_IT.md. The feature list now has 34 of 70 features working.

Next: relate two cards in one of your own folders and tell me what annoys you. After that comes step 9, moving and deleting real files with the lock on each card.
