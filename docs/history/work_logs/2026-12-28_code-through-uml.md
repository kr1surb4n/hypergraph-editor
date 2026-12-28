# Changing the code by changing the UML (step 45)

Design: `docs/design/slices/2026-12-28-changing-uml-design.md`.

**Done:** `python_names.py` finds every place of a class or a member with the scopes of Python: through imports, other names, types written as texts, families of classes, and objects whose type the code says. `python_changes.py` reads lines written as in UML and turns them into the smallest change: members, bases with their imports, new and deleted classes. The editor got the entries on class cards, the double-click on a line, the word "extends" and the questions.

**Decisions:** another name and another type are two steps, because the name concerns all files. An import stays when a class stops extending another one, since others may need it. The Delete key never changes code. A file with unsaved words is not changed from the diagram.

**Found on the way:** drawing a diagram looked at the disk for every card and could hide a change from the next look (step 44); now only a look reads the disk, and the diagrams compare versions. Files ending with `.pyi` were not known as Python by the pieces. A question that opens right after another one is only shown when a frame was drawn between them. A name that is an attribute and a method at once crashed the change and is now refused.

**Checks:** 1476 random changes in copies of real projects (renaming, changing, adding, deleting, extending, new classes): each result was read by Python, had the wanted classes, and undo gave the same bytes. The slowest took under 3 s, in a project with many files.

`test_a_long_note` failed once more by 13 ms in a full run (the first time was in step 42). It told waiting from not waiting by only 0.05 s, so its program now sleeps 1 s and the limit is 0.5 s instead of 0.15 s.

## Summary

**Step 45 is done: you can change Python code by changing its class diagram.**

- **Double-click a line of a class** (`+ price: float`), change it, press Enter. Only that part of the file changes. A new name shows all places first and renames them everywhere.
- **Right-click a class:** add an attribute or a method, rename the class, or make a new class, also one that extends this one.
- **Relate two classes with the word `extends`** and the code gets the base class and the import. *Stop extending* on the arrow takes it away.
- **Removing a box still changes only the view.** *Delete from the project…* is the separate entry: it lists what would stop working and asks.
- **Ctrl+Z on the canvas takes every change back,** in all files at once.

How I checked it: all 1660 tests pass. 1476 random changes in copies of real Python projects left readable Python each time, and every file was the same as before after undo.

Things to know:

- Places where nobody can tell the type of an object are listed without a tick. Look at those before you rename.
- A class can only extend one that stands above it in the same file, or in a file that does not import it back. Otherwise the app says why not.
- I also fixed a fault from step 44: the diagram could miss a change in the code when it was redrawn at the wrong moment.
