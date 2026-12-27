# Watching the disk (step 10) — design

**In one sentence:** what happens to the files shows on the canvas within about a second, and nothing you were doing is lost.

## Approaches

| | Way | Result |
|---|---|---|
| chosen | Look twice a second whether anything differs, and take over only the difference | no new package, works on every disk; slow folders are looked at less often |
| – | Let Linux report changes (inotify) | instant, but silent on network disks, needs a package or a thread |
| – | Press Reload automatically | loses undo, selection and unlocked cards every time |

## Rules

- New files appear below everything else, vanished ones leave, renamed ones keep place, group and relations. The status line says what came or went.
- A vanished file's place and relations are kept and return with the file.
- **Undo survives.** Taking back an older step never removes a new file and never brings back a card without a file. A file renamed outside is followed in the history too.
- A change in the list of files must look the same twice in a row before it counts, because programs save by quickly swapping files. Changed contents show at once.
- Nothing happens while the mouse is dragging.
- Portals, linked files and notes, and relations from folders above are watched too.
- A card whose file vanished or was renamed outside is locked again.
- When another program writes this very canvas, a message says so. Nothing is merged yet (step 15).
- Watching writes nothing.
