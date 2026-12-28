# Analysing the hypergraph in plain words (step 47)

Design: `docs/design/slices/2026-12-28-analysing-design.md`.

**Done:** `whole.py` in the library brings the libraries of a folder and all below it together; `analysis.py` asks HyperNetX (shortest ways, close groups) and XGI (parts, degrees, contained relations, distances) and says the answers as sentences with the things they speak of. New command `hypergraph analyse`. In the editor `analysing.py` asks another process, so the window never waits for the big libraries.

**Decisions:** the two libraries are an extra (`pip install hypernetx xgi`, or the extra `analysis` of this package) and are loaded in `analysis.py` alone. The frame of a class diagram does not count, because it is only a view; any other group around everything is named once and left out. The search for close groups has some chance in it and always starts the same way, so the same question gets the same answer.

**Checks:** 248 random hypergraphs (up to 60 things, 70 relations): parts, what falls apart without a thing, and contained relations were the same as counted by hand, and asking twice gave the same sentences. Times with six processes side by side: 500 things 15.5 s, 1500 things 18.5 s, 6000 things 1.7 s with the slow questions left out.

Tried with HyperNetX 2.4.3 and XGI 1.1. Together they bring about 500 MB of other packages.

## Summary

**Step 47 is done: the app says in plain sentences what stands out among your relations.**

- **Right-click the canvas → *Analyse the relations…*.** It works in the background, then a list opens.
- **The sentences say:** whether everything hangs together, what is joined most, what holds the most together and what would fall apart without it, which things belong closely together, and which relations repeat each other.
- **Click a sentence** and its things are chosen and in sight, also when they are in another folder.
- ***Keep it as a note*** puts all sentences on the canvas.
- **In a terminal:** `hypergraph analyse` says the same.

It looks at this canvas and all folders below, and also at the arrows of UML diagrams and tests. For the library of this project it says, for example: “PythonClasses” holds the most together; without it, its part would fall into 4 parts.

How I checked it: all 1716 tests pass, and 248 random hypergraphs gave the same numbers as counting by hand.

Things to know:

- It needs HyperNetX and XGI. They are installed in the copy; the app itself runs without them and says how to get them.
- It takes a few seconds. Above 500 things it leaves out the close groups, above 1500 the shortest ways, and says so.
