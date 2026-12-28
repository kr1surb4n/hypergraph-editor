# Tests, fixtures and documents joined to their code (step 46)

Design: `docs/design/slices/2026-12-28-joined-to-code-design.md`.

**Done:** `joined.py` in the library finds tests, fixtures and documents for a file, a class, a function or a method. Fixtures are looked up the way pytest does it, and what a fixture hands over has its type. `joined_cards.py` in the editor makes the cards of pieces and the arrows, which are never saved.

**Decisions:** nothing is joined before somebody asks for it. Arrows depend on the words of the files alone. In documents a name counts in backticks and code, elsewhere only when it is no ordinary word, and a name that several files have needs the name of its file beside it.

**Found on the way:** files of a package that was opened itself know each other by the name of that folder; those imports were not followed, also not in UML diagrams (steps 44, 45). Folders that a package builder left behind (`*.egg-info`) are left out now.

**Checks:** this project (275 Python files, 244 documents): 1240 of 1340 tests joined. A check that the name of the code stands in every direct test found 113 of 4433 without it; samples from them were all right, because they use the class through a fixture. Four installed packages with tests (`bs4`, `psutil`, `jeepney`, `colorama`) were read too.

## Summary

**Step 46 is done: tests, fixtures and documents find their code by themselves.**

- **Right-click a Python file or a class → *Show its tests and documents*.** Beside it appear the test functions, the fixtures and the paragraphs that speak of it, one card for each file.
- **Arrows say "tests", "sets up" or "describes".** They come from the words in the files: change the words, and the arrow goes or comes back.
- **The pieces are the real text.** Double-click one to edit it.
- **Choose the entry again** to add what is new. For a file, the message also names what no test uses.

How I checked it: all 1679 tests pass. In this project 1240 of 1340 tests were joined to their code, and I looked into every group that seemed wrong; those were right (they reach a class through a fixture).

Things to know:

- Only names are followed. A test that starts a program from outside is not joined.
- Tests are looked for in the folder you opened and below. Open the folder that holds both the code and the tests.
- A very big project takes a moment: 1.7 s the first time here, 0.8 s after a change.
- UML arrows now also work when you open a package folder itself (`from mypackage.x import …` inside `mypackage`).
