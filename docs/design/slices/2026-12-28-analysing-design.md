# Analysing the hypergraph in plain words (step 47)

**Goal:** what HyperNetX and XGI find out about the relations, said in sentences that lead to the things they speak of.

**In the editor:** right-click the canvas → *Analyse the relations…*. It works in the background; then a list of sentences appears. A click on one selects its things and brings them into sight. *Keep it as a note* writes the sentences on the canvas.

**In a terminal or on a command card:** `hypergraph analyse [FOLDER]` says the same sentences; `--here` leaves the folders below out.

**What is looked at:** all relations and groups of this canvas, also the arrows that come from code (UML, tests), and those saved in the folders below. A group counts as something that joins its members.

**What is said, when there is something to say:**

1. How much there is, and whether it falls into parts that nothing joins (XGI).
2. What is joined most (XGI).
3. What holds the most together: the shortest ways between other things lead through it (HyperNetX), and into how many parts everything would fall without it (XGI).
4. Which things belong closely together (HyperNetX, communities).
5. Relations that say the same or lie completely in another one, and the two things that are farthest apart (XGI, HyperNetX).

**Without the libraries** the editor works as before; the entry says how to install them (`pip install hypernetx xgi`).

**Limits:** ways are looked at up to 1500 things, close groups up to 500, because they take long; the answer says what was left out. After two minutes it stops.
