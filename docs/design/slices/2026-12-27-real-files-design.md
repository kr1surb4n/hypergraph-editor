# Changing real files (step 9) — design

**In one sentence:** unlock one card, then rename its file, move it to another folder or put it in the trash, and take that back with Ctrl+Z.

**Decided by the user (2026-12-25):** every real file is locked; you unlock the one element you want to change.
**Proposed to the user, then built (2026-12-27):** delete means the trash; leaving or reloading the canvas locks everything again.

## Approaches

| | Way | Result |
|---|---|---|
| chosen | File changes are commands like all others, with their own scope and a lock in the policy | one history, one undo; nothing can go around the lock |
| – | Call the system's file manager | no undo here, and cards lose their place and relations |
| – | One switch "allow file changes" for the whole canvas | the user decided against it |

## What a person does

1. Right-click a file or folder → **Unlock for changes**. The card gets an orange frame and says "unlocked".
2. Right-click again: *Rename on disk…*, *Move to folder…*, *Move to trash…*, *Lock again*.
3. *Copy file…* needs no unlocking, because it changes nothing that exists.
4. Ctrl+Z takes any of it back.

## Rules

- **Nothing is ever overwritten.** A taken name is refused, also when it was taken a moment ago (the system call itself refuses).
- Nothing is ever erased. Delete is a move to the desktop's own trash, where the file manager can restore it too.
- Moving to another disk is refused, because it would mean copy and erase.
- A renamed file keeps its place, look, group and relations; portals and links on this canvas follow a renamed or moved folder.
- A file that leaves this folder takes its card and its relations along. The question before the trash says how many. Undo brings all back.
- Undo refuses, with the reason, when the file is not where it was left, is another file by now, or its old name is taken. Redo needs the card unlocked.
- Links, and things seen inside a portal, cannot be changed from afar. Go to their folder.
- A folder that is open in the trail cannot be moved.
- Every change is one line in `.canvas/file_changes.log`.

## Not now

Several files at once, copying folders, moving by dragging onto a folder, links on *other* canvases that follow a renamed file.
