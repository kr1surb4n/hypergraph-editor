# Text that grows, and levels — 2026-12-25

**Asked:** explain the open decisions; list every planned feature with a mark; text proportional to its box; everything on one level with a control to move it.

**Done**

1. Text: a card is laid out at its normal size and then enlarged. The tighter side decides. Names keep at least 9 pixels on screen while there is room.
2. Levels: `z` on every card, saved only when it is not zero. A group's level counts for everything inside it, and its frame never lies above its members.
3. `docs/FEATURES.md`: 70 features from both attempts, checked against the code.
4. Decided by the user: real files are locked and are unlocked card by card (step 9).

**Consequence worth knowing:** enlarging a preview in proportion shows the same words, bigger. Making it only wider or taller shows more.

## Summary, 2026-12-25 09:00: Hypergraph: text size, levels, feature list, decisions explained

Try the two new things (points 4 and 5):

```bash
cd /home/kris/00___Castle/70__WorkShops/hypergraph-v2 && ./tasks.sh run ~/some/folder
```

Drag a card's corner to see its text grow, then press `]` to lift the card one level. All 489 tests pass, and everything is committed.

#### 1. The decision, explained

A **named relation** is a sentence between two cards: "`login.py` *implements* `plan.md`". It isn't built yet.

The question is where you see it. Say you write that sentence while you are in the folder `project`, and both files are in `project/work`:

- **A. Only where you wrote it.** You see it in `project`. Inside `work` you see nothing.
- **B. Also in the folders below.** You see it in `work` too, because both files are there.

I recommend **B, shown in a paler colour with "from project" on it**. You never lose a relation by walking into a folder, and you can see where it comes from.

#### 2. Locked files

Your decision is written down for step 9: every real file is locked, and you unlock only the card you want to move or delete. It isn't built yet. I suggest two additions: delete moves the file to the trash, and the card locks itself again when you leave the canvas.

#### 3. List of all features

The full list is in `docs/FEATURES.md`. It has 70 features, each marked, with a column for what the first version had: **29 work, 4 partly work, 35 are not built, 2 were left out on purpose.**

The first version's window had four things this one lacks:
1. Selecting cards by drawing a rectangle
2. Taking one card out of a group
3. Typing directly on a note
4. Folders in tabs

The biggest missing parts are relations and arrows, real file operations, list and table views, live cards, and noticing new files without F5.

#### 4. Text size: done

- Names and content grow with the box. A box twice as big has letters twice as big.
- Names stay readable when you zoom out, as long as the box has room.
- Enlarging a card evenly now shows the same words, bigger. To see more of a file, make the card only wider or only taller.
- What you see inside a portal does not grow with its frame. It keeps its own zoom, on the mouse wheel.

#### 5. Levels: done

- Everything starts on level 0. If two cards on the same level overlap, the one added later is on top.
- `]` moves a card up one and `[` down one. With Shift, it goes to the very top or bottom.
- There are also **Up one** and **Down one** buttons, and the same choices in the right-click menu.
- The bottom line shows the selected card's level. A group moves with everything in it.

#### 6. Copying from tldraw and Excalidraw

Yes, I can rebuild their features here. Their code can't be pasted in, because it is made for web browsers and this is a Python program. Excalidraw's code is [free to reuse (MIT)](https://github.com/excalidraw/excalidraw/blob/master/LICENSE). tldraw [needs a licence key for production use](https://tldraw.dev/sdk-features/license-key), so I would copy only its ideas.

Worth taking, best first:
1. Arrows that stick to cards, with words on them
2. Selecting with a rectangle
3. Lining cards up, with snapping
4. Duplicate, copy and paste
5. Locking a card in place

I would skip freehand drawing and working with several people at once.

#### 7. What I would add

1. **Arrows with words.** This is the named relation from point 1, and the heart of a hypergraph.
2. **An "Open folder" button.** Today you can only choose the starting folder in the terminal.
3. **Search:** type a name and jump to the card.
4. **Rectangle select, and taking a card out of a group.**
5. **Noticing new files by itself.**

Your last sentence arrived garbled: "the dialog to probably open the enchanted copper". What did you notice about that dialog?

Next: answer **A or B** for point 1. Then I can start on the arrows.
