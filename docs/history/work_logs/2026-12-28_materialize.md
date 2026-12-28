# Turn a group into a real folder — 2026-12-28

**Asked:** put typed commands, input and values in names into the plan (now step 18), then step 14.

- `materialize.py` works out what goes into the folder and what stays, and makes the folder as one step. When a file cannot be moved, those already moved go back.
- Real files need their lock opened, one by one, as for every other change to files.
- Ctrl+Z puts the files back and the folder in the trash, but never when somebody worked in the folder.

**Found on the way**

- Older bug: a group that lost its last card to another group left relations pointing at nothing. Fixed, with a test.
- After a mistake confirmed with Enter, the text field lost the keyboard. Fixed.

- A running script would have lost its card, and with it *Stop*, when its file moved. Now the app asks to stop it first; the same goes for rename, move and trash.

**Checked:** 1,500 random canvases, 833 folders made, undone and made again: no file lost, every undo exact.

## Summary, 2026-12-28 02:46: Hypergraph: step 14, a group becomes a real folder

Step 14 is done: right-click a group's frame, "Turn into a folder…", type a name, and the group is a real folder.

cd /home/kris/00___Castle/70__WorkShops/hypergraph-v2 && ./tasks.sh run ~/some/folder

Try it:
1. Group a file and a note (Ctrl+G).
2. Right-click the file, "Unlock for changes".
3. Right-click the frame, "Turn into a folder…".
4. Ctrl+Z takes it back.

How it behaves:
- Every real file in the group must be unlocked first, each one. Otherwise nothing happens and the locked ones are named.
- Notes become text files (.md). Untick the box to keep them as notes. Notes with ${name} always stay notes.
- Arrangement, inner groups and relations go along. A relation to something outside stays, with a link to what moved.
- Ctrl+Z puts the files back and the folder in the trash, but is refused once anything in the folder was changed.
- Limit: links on other canvases to what was in the group say "Source not found".

Fixed on the way: relations could point at a group that no longer existed; the file of a running script can no longer be moved, trashed or renamed until you stop it.

Typed commands, input to programs and values in names are now step 18.

All 811 tests pass, and in random rounds about 1,000 folders were made and undone without losing a file. Everything is committed. 49 of 74 features work now, 8 more partly.

Still open: should scripts always wait for Run after you open a canvas? (rule 11)

Next: step 16 is using the app for a day on a real folder and writing down what annoys. Or say "start step 18".
