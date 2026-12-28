# Names between files (step 43)

**Goal:** a name that several files share, such as a class in HTML and its CSS, can be followed from any of them, and renamed everywhere in one step.

**Names that connect:** classes, ids and variables (`--color`) of web pages. They stand in HTML, in CSS, in JavaScript that asks for them (`querySelector`, `classList`, `getElementById` …), and in styles and scripts inside a page. Links to files (`href`, `src`, `url()`, `@import`) are followed too.

**Sure and unsure:** what the language itself says is sure. A name that merely stands as a whole word in some other string of a script is unsure. A name glued together by a script (`item-${n}`) is not found; nobody can know it.

- **Where is it (F12):** a list of all places in the files of this folder and below. A click goes there.
- **Rename everywhere (F2):** asks for the new name and lists all places with ticks. Sure ones are ticked, unsure ones are not. All files change in one step or none does; Ctrl+Z on the canvas takes it back. Editing text needs no unlocking.
- **What belongs together:** a piece on a card has the entry *Add what belongs to it*: the rules and scripts of an element, or the elements of a rule.

**Which files:** HTML, CSS and JavaScript of the folder and below, without hidden folders and `node_modules`. Files are read again only when they changed.

**Not in this step:** names in Python, which come with the UML (steps 44 and 45); renaming a file together with the links to it.
