# The library as commands, and changes that go back (step 37) — design

**In one sentence:** the four doors of the library are commands for scripts and cards, and what you change in a group that catches lines comes out at its other side.

**From the approved plan:** "The library's four doors are also commands: a card runs the library's `find` or `watch`, and an arrow carries the answer on." "What you change on such cards comes out at the other side of the group as lines. Connect that to the library's `change` and the way is closed. Without such an arrow the cards are read-only."

## The four commands

| Command | Says or does |
|---|---|
| `hypergraph get [FOLDER]` | everything the library keeps: relations and groups |
| `hypergraph find [FOLDER] [--about THING] [--word WORD] [--above]` | relations; `--words` gives sentences for people |
| `hypergraph watch …` | like `find`, and then every change, until it is stopped |
| `hypergraph change [FOLDER]` | reads lines and writes them into the library |

They speak the lines of step 27. Every script and command on a canvas finds `hypergraph` without installing anything.

- One line is new: `{"all": true}` says "that was everything". `watch` never ends, so this is how a group learns that something is gone.
- Things of other folders are called `../plans//note:4`. `change` does not touch those; they are changed in their own folder.
- Pipes are only in `get`: they say how something runs and nothing about things.
- `change` refuses a thing that nobody knows, and does not rename things: their names come from their files and notes.

## Closing the way

`hypergraph watch design` → **group** → `hypergraph change design`

A group with an arrow in and an arrow out sends **only what you change**: words, the direction of a relation, a relation you remove, and a new relation between cards that came through this group.

- **A change waits until the program says the same.** An older answer that is still on its way does not overwrite it. The title of the group says how many wait; they are saved with the canvas and go out with the next *Run*.
- **When somebody else changed the same thing after yours went out**, the newer state counts and the line at the bottom says so.
- **Removing a card only removes it from this view.** Removing a relation removes it at the source.
- **Ctrl+Z sends the old state.**
- *Forget my changes* in the menu of the group gives up what was not taken.
- Without the arrow out, the cards are read-only as before.

**In one click:** right-click a folder or a portal → *Show its relations here, live*. It makes the two commands, the group and the arrows, and runs them.

## No copies of copies

What came through a plug is saved in this folder's library too, because it lies on this canvas. A folder that watches itself would copy its copies forever. So the library marks them as `copy`, and the commands leave them out. *Make it my own* takes the mark away.

## Approaches

| Way | For | Against |
|---|---|---|
| **A change waits in the group until it is confirmed (chosen)** | no race, survives closing the window | needs a memory in the group |
| Send and forget | little code | an answer that was already on its way overwrites the change, and nobody sees it |
| The group passes on all it gets, changed or not | like a filter | an old state on its way could undo a change at the source |

## Not in this step

A portal in the middle still passes on what arrives and sends no changes. New things cannot be made through a group. Doors for other programming languages come with step 50.
