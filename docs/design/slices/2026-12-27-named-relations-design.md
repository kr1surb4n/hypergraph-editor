# Named relations (step 8) — design

**In one sentence:** choose two or more cards, say in words how they belong together, and find that sentence again from every folder where the cards are.

**Decided by the user (2026-12-27): B.** A relation written in `project` also shows in `project/work` when all its ends are there. It is paler and says "from project".

## Approaches

| | Way | Result |
|---|---|---|
| chosen | A relation is one more thing on the canvas, with `ends` | undo, selection, hiding and saving come for free; later a relation can point at a relation |
| – | A separate list of relations beside the cards | a second set of commands, undo and selection |
| – | Copy the relation into every folder below | copies drift apart; the origin design forbids it |

## What a person does

1. Click a card, Ctrl+click another, press **R** (or *Relate*, or the menu). Type a word or click a suggested one.
2. An arrow appears with the word on it. The first chosen card is the subject: `login.py — implements → plan.md`. With more cards, arrows go from the first to all others.
3. Drag the word to bend the arrow. Double-click it to change it. Delete removes it.
4. Right-click the word: *Go to …* follows it to an end; *Turn around* makes the next card the subject.
5. **Relations** lists every sentence, with a search field. On a card's menu it lists only that card's sentences. A click shows the relation.

## Rules

- Stored once, in the canvas where it was written, in the section `relations`: `{placement_id, label, ends, x, y, w, h}`. `x, y` say how far the word was dragged from its natural place in the middle.
- It is drawn when all its ends are visible. A fold hides it, nothing deletes it.
- When a file is gone, the relation stays saved and the list says "not found". A file renamed in this folder keeps its relations.
- Removing a card takes its end away; with fewer than two ends the relation goes too. One undo brings everything back.
- A relation has no level of its own. It lies with the highest of its ends.
- **From parents:** every parent canvas is read, up to the home folder. An end is known by its folder and id, and a link counts as its original. A relation from above can only be changed where it was written.
- A relation of a parent that has only some of its ends here is not drawn, but it is in the list. A click goes to where it was written.

## Not now

Relations that end in relations, adding an end later, HIF, graph view (step 11). Writing a relation straight to something inside a portal: first *Use on this canvas*.

## Order of work

1. Model, commands, saving. 2. Relations from parents, list. 3. Drawing, pointer. 4. Window. 5. Documents and pictures. Each with its tests, each its own commit.
