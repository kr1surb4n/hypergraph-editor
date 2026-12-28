# Turn a group into a real folder (step 14) — design

**In one sentence:** right-click a group → *Turn into a folder…*, type a name, and what was in the group is in a real folder with the same arrangement.

It follows 10.8 in `docs/history/origins/2026-10-30-hypergraph-workbench-design.md` and rule 9 (real files are locked).

## Approaches

| | Way | Result |
|---|---|---|
| chosen | One command makes the folder, its canvas and its files, then moves the unlocked files, as one step | either everything happens or nothing; one Ctrl+Z |
| – | Make the folder, then use *Move to folder* for every file | arrangement, relations and inner groups are lost |
| – | Write a folder of links and leave the files where they are | not a real folder; the files are still elsewhere |

## Rules

- The folder is made inside this folder, and its name must be free. It can be moved afterwards like any other.
- **Real files in the group must be unlocked, each one.** Otherwise nothing happens, and the locked ones are named.
- **Notes become text files** (`.md`, named after their first words). A box in the dialog keeps them as notes. A note that uses a value such as `${place}` stays a note, because a file cannot fill it in.
- Places, looks, inner groups, links, portals and relations between things in the group move to the canvas of the new folder. Paths in links and portals are rewritten.
- Values that hold in the group go along on a frame around everything in the new folder.
- A relation to something outside stays here. Its inner end becomes a link to the thing in the new folder; an end that was the group itself becomes the folder. Where no link is possible (a portal, an inner group, a relation), nothing happens and the reason names it.
- The folder's card takes the place of the group, also in an outer group.

## Taking it back

- Ctrl+Z puts the files back and moves the new folder to the trash; nothing is erased.
- When something in the new folder changed since, nothing is taken back and the reason is said.
- When a file cannot be moved on the way, those already moved go back and the new folder disappears again.

## Not in this step

Turning a folder back into a group; links on other canvases that point at what moved.
