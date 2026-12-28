# Links to other canvases (step 21) — design

**In one sentence:** a small card with an underlined name; one click goes to the other canvas, a right-click opens it in a new window.

**Asked by the user (2026-12-28):** "we need links to other canvases implemented - left click we follow, from right click context menu we open new window".

## What a person does

1. Right-click an empty place → *Add canvas link…* → type a folder, choose one, or *Browse*. Or right-click a portal → *Show as a link*.
2. Click the link: this window goes there. The trail at the top leads back.
3. Right-click → *Open in new window*.
4. Drag it to move it. To choose it without following: Ctrl+click, a rectangle, or right-click.

## Approaches

| | Way | Result |
|---|---|---|
| chosen | A portal with one more look, `canvas_link` | target, `${values}`, `~`, following a renamed folder, new window, undo and saving are there already; portal and link turn into each other |
| – | A new kind of card | all of that a second time |
| – | Folders and portals follow on one click too | choosing and dragging them would become risky |

## Rules

- A click follows when the pointer did not move and neither Ctrl nor Shift was held.
- The second half of a double-click must not do anything on the canvas that just opened. For half a second after following, the left button does nothing.
- In a list and a table a click chooses the row, as for everything there; a double-click follows.
- A link whose folder is gone stays, says *Folder not found*, and works again when the folder returns.
- The word "link" was already used for things borrowed from another canvas (violet frame, ↗). In menus the new one is always a **canvas link**.

## Not in this step

Links inside the words of a note: they come with rich notes (step 32).
