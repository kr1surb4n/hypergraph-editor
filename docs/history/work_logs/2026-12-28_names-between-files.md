# Names between files (step 43)

Design: `docs/design/slices/2026-12-28-names-between-files-design.md`.

**Done:** `shared_names.py` in the library finds classes, ids, variables and links in HTML, CSS and JavaScript, also in styles and scripts inside a page, and prepares another name for them. The editor got F12, F2, the menu entries and the question with ticks (`rename_dialog_dpg.py`).

**Decisions:** what the language says is sure; whole words in other texts of a script are listed but not ticked; parts of names beside something filled in are left out. A renaming over several files is one step of the canvas (`FilesStep`), written completely or not at all. Unsaved words have to be saved first.

**Checks:** 324 random names in copies of real sites renamed and taken back: each time as many places as before, no old name left, and every file the same afterwards. The slowest folder took 0.9 s to read the first time.

## Summary

**Step 43 is done: a class in a page, its CSS and its scripts are connected. You can jump between them, and rename the class everywhere at once.**

- **F12** on a class, id or `--variable` lists every place where it stands. A click goes there.
- **F2** gives it a new name in all files in one step. You see all places first and can untick some. Ctrl+Z on the canvas takes it back.
- **Right-click a piece on a card → *Add what belongs to it*:** the rules and scripts of an element appear on the same card.
- **Links to files** (`href`, `src`, `url()`) can be followed with F12 too.

How I checked it: all 1603 tests pass, and 324 random names in copies of real sites were renamed there and back, with every file the same as before.

Things to know:

- A name that is only a word in some other text of a script is listed without a tick, because it may mean something else.
- Names that a script puts together (`item-${n}`) are not found.
- Names in Python come with the UML, in steps 44 and 45.
