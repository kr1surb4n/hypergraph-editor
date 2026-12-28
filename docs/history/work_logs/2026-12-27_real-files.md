# Changing real files — 2026-12-27

**Asked:** step 9. Decided earlier by the user: locked, unlocked per card.

**Own calls, proposed before:** delete means the desktop trash; leaving or reloading the canvas locks again. New: copying needs no unlocking.

**Done**

1. Design: `docs/design/slices/2026-12-27-real-files-design.md`.
2. The lock sits in the core policy, so no command that changes a file can go around it.
3. `files.py`: rename and move refuse a taken name inside the system call itself; trash as the desktop standard describes it; every change can be taken back or refuses with a reason.
4. File commands can now be undone. The old rule "file commands are never undoable" was replaced on purpose, with its test.
5. Tests use a throwaway trash, never the real one (`tests/conftest.py`).

**Checked:** all tests; pictures of the real window; the real trash got nothing from the tests.

## Summary, 2026-12-27 23:31: Hypergraph: step 9, changing real files, is built

Step 9 is done: you can rename, move, copy and trash real files. Try it on a folder you don't mind changing:

cd /home/kris/00___Castle/70__WorkShops/hypergraph-v2 && ./tasks.sh run ~/some/folder

1. Right-click a file, choose "Unlock for changes". Its name now starts with "unlocked".
2. Right-click it again: Rename on disk, Move to folder, or Move to trash.
3. Press Ctrl+Z to take it back.

How it keeps your files safe:
- Only the card you unlocked can be changed. It locks again when you leave or reload the canvas.
- Delete means the trash of your desktop, after a question.
- Nothing is ever overwritten. If the name is taken, it refuses.
- Ctrl+Z works until you leave or reload the canvas. If the file was changed around in the meantime, it refuses and says why.
- Every change is listed in .canvas/file_changes.log.

Three things I decided:
- Copying a file needs no unlocking, because it changes nothing that exists.
- A renamed file keeps its place, group and relations.
- A file you move away or trash takes its card and relations with it. Ctrl+Z brings them back.

Limits:
- One file at a time, and folders can't be copied yet.
- Trash and move only work within one disk. Otherwise it refuses.
- Links to the file on other canvases don't follow a new name or place. They say "Source not found".

All 581 tests pass, and everything is committed. The tests use a throwaway trash, never yours. 35 of 70 features now work.

Next: unlock one unimportant file, trash it, and press Ctrl+Z. If that feels right, say "start step 10": new files appear without pressing Reload.
