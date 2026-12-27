# The graph perspective (step 11) — design

**In one sentence:** press G and the same window shows only what is related, arranged so that every relation reads from left to right.

## Approaches

| | Way | Result |
|---|---|---|
| chosen | The same cards with a second place each; the window shows one perspective or the other | selecting, relating, undo, saving and searching work in both without a second version |
| – | A graph drawn as one more card on the canvas | too small to work in, and two selections in one window |
| – | A window of its own with its own data | copies that drift apart |

## Rules

- A perspective belongs to the **window** and is not saved. It stays when you enter another folder. Each perspective keeps its own zoom and place.
- The graph shows relations and the things they join, also things in folded groups. Hidden cards stay hidden.
- Layout: the subject left, the word in the middle, the objects right. The same relations always give the same picture.
- A thing you drag stays where you put it (saved as `graph: [x, y]` on the card). *Tidy up* forgets these places. Moving in the graph never moves anything on the canvas, and the other way round.
- Levels, groups and sizes belong to the canvas. In the graph they are refused with a reason.
- **A relation can point at a relation.** Its word is then an end like a card. Removing a relation removes what points at it when fewer than two ends stay. Relations in a circle are kept in the file but not shown.
- *Most connected* counts in how many relations a thing takes part.

## HIF

The official format: https://github.com/HIF-org/HIF-standard. Export writes a new file and never overwrites one.

| Here | In HIF |
|---|---|
| card | node, with `name`, `kind`, `path`, `text` in its attributes |
| relation | edge, with `name` |
| subject / objects | `tail` / `head`; the file is `directed` |
| relation as an end | a node with the edge's id and `kind: relation` |

Hidden things and relations from folders above are not exported. In files of other programs, names count only within that file (by its file name), so two files that both count from zero do not mix.

Import finds known cards by their id, makes notes of unknown nodes, and is one undo step. Weights and attributes this program does not use are kept and exported again. Edges with fewer than two nodes cannot be shown; the message says how many were left out. Importing the same file twice adds nothing.
