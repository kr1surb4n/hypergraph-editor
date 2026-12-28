# Build your own application (step 50)

Design: `docs/design/slices/2026-12-28-own-applications-design.md`.

**Done:** `easy.py` (`Hypergraph`, `Relation`) says the four doors in everyday words, with names instead of ids. `talking.py` and the command `hypergraph talk` open them to every language over a pipe. `examples/` has four programs, and the tutorial's code is run by the tests. `library/pyproject.toml` and `./tasks.sh library` make a package of the library alone. The editor counts things without a card, and shows them as notes arranged along their relations.

**Decisions:** no server and no port: a program starts the library itself and talks over its own pipe. The same sentence twice is one relation. When two things have the same name, nothing is guessed. The notes of such things are marked as a view, so undo, Delete and reload never touch what the program wrote.

**Found on the way:**

- Relations of other programs about their own things were in no picture of the editor: not on the canvas, not in 3D, not in the analysis, and nothing said so.
- Taking back *Show what programs wrote here* first took the program's relations with it. A test found it before it was ever committed.
- A mistake of step 48: between looking for the library and reading it, the library could move, and a reader saw an empty one. The full test run found it. Reading now looks again, and a change looks only after it has the folder to itself.
- A question that still ran in the background was not stopped when another folder was opened.

**Checks:** six programs read 1,291,382 times while the library moved 19,594 times, without one wrong answer. The library's tests also passed with Python 3.11 and 3.12 in containers and with the package installed alone in 3.13; that was before the correction above, which changes nothing that depends on the version.

## Summary

**Step 50 is done, and with it the whole roadmap: all 32 steps of your plan, 19 to 50.** You can now build your own application on the library, and see in the editor what it writes.

Try it in three lines of Python:

```python
from hypergraph_library import Hypergraph
graph = Hypergraph(".")
print(graph.join("Paint the wall", "waits for", "Buy paint"))
```

- **Tutorial:** `docs/tutorials/build-your-own-application.md`, made for about ten minutes.
- **Four examples** in `examples/`: a to-do list, a program that tells every change, a cook book in JavaScript, and a shell script.
- **Every other language:** `hypergraph talk FOLDER` answers one line of JSON with one line of JSON.
- **Without the editor:** `./tasks.sh library` makes a package of the library alone. It needs nothing but Python 3.11 or newer.
- **In the editor:** right-click the canvas → *Show what programs wrote here*. Each thing becomes a note. Taking such a note off the canvas never deletes what the program wrote.

The other steps since your last message:

| Step | What you can do now |
|---|---|
| 47 | *Analyse the relations…* says in plain sentences what stands out |
| 48 | keep very big libraries in a database (SQLite), and go back to text |
| 49 | press `3` and fly through everything in 3D |

How I checked it: all 1842 tests pass, and they also run the examples and the code of the tutorial. The library alone was tried with Python 3.11, 3.12 and 3.13.

I found and fixed one mistake of step 48: while a library was moving into the database, another program could see it empty for a moment. Now 1.3 million reads during 19,594 moves were all right.

The original project was not touched, and nothing was pushed anywhere.

Next: run `./tasks.sh run` with one of your folders, in `/home/kris/00___Castle/70__WorkShops/hypergraph-v2`, and press `3`.
