# Unix links (step 22) — design

**In one sentence:** a Unix link in the folder gets a card that says where it leads; it can be followed, and new ones can be made.

**From the approved plan:** "Unix links show where they lead. Removing one never touches what it leads to. Circles are stopped."

Until now Unix links were left out, because reading through them could go round in circles.

## What a person does

1. Sees a card with `→ ../other/file` below its name. A link to a folder looks like a folder, one to a file like a file.
2. Double-clicks it: a folder is entered; for a file the canvas where the original lies opens with the original chosen. *Go to where it leads* in the menu does the latter for both.
3. Makes one: right-click a file or folder → *Make Unix link…*, or right-click an empty place → *Add Unix link…*.

## Approaches

| | Way | Result |
|---|---|---|
| chosen | The card of a file or folder, plus `leads_to`, read from the disk each time | previews, properties, scripts, groups, relations, renaming and the lock work as for every file |
| – | A new kind of card | all of that a second time |
| – | Turn Unix links into canvas links | the real file would be hidden, and links to files impossible |

## Rules

- `leads_to` is a fact of the disk. It is never saved on the canvas.
- A folder is listed one level deep, and entering one goes to its real place. So a circle ends at a step of the trail that is there already.
- A link that cannot be followed (nothing there, no permission, a circle of links) stays, in the warning colour: *Cannot be reached*.
- Links to devices, sockets and pipes are left out, like those things themselves: reading them could stop the window.
- Making a link changes and moves no file, so nothing has to be unlocked, as for a copy. Undo puts the link in the trash.
- Renaming, moving and trashing a link needs the lock opened, and touches only the link.
- New links are written relative to their folder, so a project can move as a whole. A path typed with `/` or `~` in front stays complete.
- A relative link is not moved to another folder, also not with a group: from there it would lead elsewhere. The reason is said.

## Not in this step

- Links are not corrected when the file they lead to is renamed. That would change real files nobody unlocked. They say *Cannot be reached*.
- Links whose own name starts with a dot are hidden like all such files.
