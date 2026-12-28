# Tests, fixtures and documents joined to their code (step 46)

**Goal:** from a class or a Python file to the tests that try it, the fixtures that prepare it and the documents that speak of it, without writing any of these joins by hand.

**How:** right-click a class card or a Python file → *Show its tests and documents*. Beside it appears one card of pieces for each file that belongs to it: the test functions, the fixtures, the paragraphs. The pieces are the real text, so a double-click edits them (step 42).

**Arrows** say "tests", "sets up" or "describes" and lead to the class or file. They are not saved: they stay as long as the pieces really speak of the code, and vanish when they do not any more.

**What counts:**

- *Tests:* functions `test…` in files `test_*.py` or `*_test.py`. A test belongs to code that it uses itself, or through a fixture or a helper of the tests. Those that use it themselves come first.
- *Fixtures:* functions marked with `fixture`, found the way pytest does: in the class, the file, then in `conftest.py` of this folder and those above.
- *Documents:* Markdown and text files, paragraph by paragraph. A name in backticks or a code block counts; elsewhere only what cannot be an ordinary word (`shop.py`, `CanvasSession`, `open_text`). A name that several files define counts only for the file that the paragraph names too.

**Again:** the same entry adds what is new and leaves the rest as it is. The message says what no test uses.

**Limits:** 12 pieces on one card, 8 cards at once, the closest first; the message says how many more there are. Only names are followed: a test that starts the program from outside is not joined.
