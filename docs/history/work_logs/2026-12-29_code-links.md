# How the code is connected (step 52)

Design: `docs/design/slices/2026-12-29-code-links-design.md`.

**Done:** `code_links.py` in the library reads which files use which others, without running anything. The analysis, the command `hypergraph analyse` and new arrows on the canvas use it.

**Decisions:** what lies in a folder counts for the card of the folder. Arrows from code are ordinary relations with the word *uses*, so graph, views and 3D know them; asking again takes old ones away and leaves drawn ones alone. At most 400 arrows are made.

**Found on the way, with real projects:**

- bash includes its own headers as `<name.h>`. Only names that belong to C or Unix are taken for those of the system.
- In a folder inside a project the files call each other by names that begin further up. Both Python and C now look at the way to the opened folder. Inside `django/db/models` that made 193 connections out of 27.
- `config.h` of bash is said to be missing. That is right: it is only made when bash is built.

**Checks:** all tests; the comparison with Python's own rules on 885 files; the window with Django, bash and Monolog.

## Summary

**Step 52 is done: you can analyse a C, C++, PHP, Python or JavaScript project.**

It did not work in your Python project because the analysis only looked at arrows that somebody had drawn, never at the code. Now it reads the code.

1. Close and open the editor again.
2. Right-click the canvas → *Show how the code is connected*. Arrows appear; `G` arranges them.
3. Right-click the canvas → *Analyse the relations…*. It says which files are used most, which need each other in circles, and which are connected to nothing.

In a terminal: `./tasks.sh hypergraph analyse FOLDER`.

Tried with real projects: Django (2871 files, 8648 connections, 5 seconds), bash in C, fmt in C++ and Monolog in PHP. For 885 files of Django the answer was compared with Python's own rules for imports: no difference.

What it does not do: say which function calls which. It looks at whole files.

Next: open your Python project and choose *Show how the code is connected*.
