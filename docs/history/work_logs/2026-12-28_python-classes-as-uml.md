# Python classes as UML that follows the code (step 44)

Design: `docs/design/slices/2026-12-28-uml-of-python-design.md`.

**Done:** `python_classes.py` in the library reads the classes of a folder: members, what they extend, and what their attributes hold, through imports and names that packages pass on. Nothing is imported or run. `class_cards.py` in the editor makes the diagram (an ordinary group with cards of the kind "class"), lets it follow the code, and gives the arrows, which are never saved.

**Decisions:** a card keeps only which class it shows. A class counts as renamed or moved when most of its members are the same. Following the code is no step of the user, so Ctrl+Z only takes back what the user did. A card that was taken away does not come back by itself.

**Found on the way:** after Ctrl+Z a diagram showed older code than the file, and a diagram that was gone asked for drawing again and again. Both came up in the check with random changes and have tests now.

**Checks:** 180 copies of real projects with 2160 random changes (rename, add, delete, break, move, take away, undo): no crash, no class twice, none forgotten, and the same cards after opening again. The library reads 403 files with 899 classes in 0.9 s; a look for changes takes 4 ms.

## Summary

**Step 44 is done: Python classes can be seen as a UML diagram on the canvas, and the diagram follows the code by itself.**

- **Right-click a Python file or a folder → *Show classes as UML*.** Every class gets a card with its attributes and methods; `+`, `#` and `-` say who may use them.
- **Arrows come from the code:** a hollow head leads to the class that is extended, an open one to a class that an attribute holds.
- **Change the code, in any program, and the diagram changes.** New classes get a card; a renamed class keeps its card and its place.
- **Double-click a class** to edit only its code. Ctrl+S saves it into the file.
- **Removing a card takes the class only out of this view, never out of the code.** *Show all classes again* on the group brings it back.

How I checked it: all 1623 tests pass, and 180 real projects got random code changes, 2160 in all, without a crash or a wrong diagram.

Things to know:

- Types are only known where the code says them (`name: str`, `self.shop = Shop()`).
- A class that was deleted from the code keeps its card, which then says "not in the code any more". You decide whether to remove it.
- One diagram shows up to 150 classes from up to 500 files.
