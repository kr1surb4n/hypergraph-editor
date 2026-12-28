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
