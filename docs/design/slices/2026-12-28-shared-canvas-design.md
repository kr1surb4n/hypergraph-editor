# Several windows on one canvas (step 15) — design

**In one sentence:** open the canvas and the graph of one folder side by side; what you do in one shows in the other, and nothing gets lost.

## Approaches

| | Way | Result |
|---|---|---|
| chosen | Each window remembers what it last read. Before saving, and when the file changes, it compares three versions: remembered, own, on disk | no server, no new format; works with any program that writes the file |
| – | A clock on every field (`merge.py` of the first attempt) | the file grows, and a program that does not keep the clocks breaks it |
| – | One window is the boss and the others talk to it | what happens when the boss is closed? |

## Rules

- Changed by one side only: that change counts. This goes field by field: one window moves a note while the other rewrites it.
- The same field changed by both: the one that saves last wins. When these are **words**, the other version is also kept aside as a file.
- Removed here and changed there: it stays. A place and a size count as one field each.
- Groups add up: both windows can put cards into one group. A card is in one group only, and groups never hold each other in a circle.
- Undo belongs to a window. It takes back only what this window changed, and leaves what others did to the same card.
- Cards that the program places by itself (new files) are no change of the user, so they never win over an arrangement.
- Saving takes a lock on the `.canvas` folder for a moment. A canvas that is unreadable or gone is never merged: ours goes on, and an unreadable one is kept aside.
- Selection, zoom, perspective and unlocked files belong to the window and are not shared.
