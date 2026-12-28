# Python classes as UML (step 44)

**Goal:** the classes of a Python file or folder as a class diagram that follows the code.

**Making one:** right-click a Python file or a folder → *Show classes as UML*. A group appears beside it, with one card for each class. It is an ordinary group: cards can be moved, related with notes, put into other groups, seen as graph, list and table.

**A class card** keeps only which class it shows (file and name). What stands on it is read from the code each time it changes: the name, what it extends outside of the diagram, attributes with their types, methods with parameters and result. `+` public, `#` with one line below in front, `-` with two.

**Arrows** are not saved either; the code decides. A hollow arrowhead leads to the class that is extended. An open one leads to a class that is the type of an attribute, and the word on it is the name of the attribute. Types come from annotations, from `self.x = Shop()`, and from parameters that are kept (`self.shop = shop`).

**Following:** new classes get a card by themselves. A class with another name or in another file keeps its card, when most of its members are the same. A class that is gone stays as a card that says so, because taking away belongs to the user. While a file cannot be read as Python, its classes stay as they were last.

**Taking a card away** only takes it out of this view (decided by the user); it does not come back by itself. *Show all classes again* on the group brings all back.

**Editing:** a double-click opens the code of this one class. Changing the code by changing the diagram is step 45.

**Limits:** 500 files and 150 classes for one diagram; folders of installed packages and hidden folders are left out.
