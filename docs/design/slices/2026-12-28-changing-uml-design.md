# Changing the code by changing the UML (step 45)

**Goal:** what the user changes in a class diagram is written into the Python files, as small a change as possible, in one step that Ctrl+Z takes back.

**A line of a card:** a double-click on an attribute or a method opens its line for editing, written the way it stands there. Enter saves.

- Another type, other parameters, another result: only that part of the definition changes. Comments and all other text stay.
- Another name: all places are listed first, as with F2 in the text editor (step 43). Places that surely mean this name have a tick; others with the same word have none.

**Menu on a class:** *Rename class…*, *Add attribute…*, *Add method…*, *New class in this file…*, *Delete from the project…*. On a line also: *Change…*, *Rename everywhere…*, *Delete from the project…*.

**Arrows:** relating two class cards with the word "extends" writes the base class into the code, with the import that it needs. *Stop extending* on such an arrow takes the base away. Arrows from attributes change with the attribute.

**Deleting** is always the separate entry *Delete from the project…*. It says what goes and lists the places that still use it, and asks. The Delete key only changes the view (decided by the user).

**What is sure:** `self.name` in the class and its family (classes that it extends or that extend it), names of classes followed through imports, objects whose type the code says, fields given by name to a dataclass, decorators such as `@name.setter`. Unsure: the same name on an object of unknown type, or as a word in a string or comment.

**Refused with a reason:** names with two underscores on both sides, a base below the class in the same file, circles (of classes or of imports), a file with unsaved words, a change after which the file would not be Python any more.
