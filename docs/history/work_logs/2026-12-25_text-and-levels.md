# Text that grows, and levels — 2026-12-25

**Asked:** explain the open decisions; list every planned feature with a mark; text proportional to its box; everything on one level with a control to move it.

**Done**

1. Text: a card is laid out at its normal size and then enlarged. The tighter side decides. Names keep at least 9 pixels on screen while there is room.
2. Levels: `z` on every card, saved only when it is not zero. A group's level counts for everything inside it, and its frame never lies above its members.
3. `docs/FEATURES.md`: 70 features from both attempts, checked against the code.
4. Decided by the user: real files are locked and are unlocked card by card (step 9).

**Consequence worth knowing:** enlarging a preview in proportion shows the same words, bigger. Making it only wider or taller shows more.
