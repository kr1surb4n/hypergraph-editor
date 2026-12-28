# Big hypergraphs in a database (step 48)

**Goal:** a library with a hundred thousand relations answers and changes as fast as a small one. Nothing else changes: the same four doors, the same commands, the same canvas.

**Where:** `.canvas/hypergraph.db` (SQLite) in place of `.canvas/hypergraph.json`. When the database is there, it is the library. The text file stays the default, because it can be read and compared by eye.

**Switching:** `hypergraph store database [FOLDER]` and `hypergraph store text [FOLDER]`. The other file is kept under a new name, never deleted. In the editor the canvas menu offers it from 2000 relations on, and offers the way back when there is a database.

**Inside:** one row for each relation, group, thing and kind, with its record as the same JSON as in the text file, so that nothing gets lost that this version does not understand. A second table says who joins what, with an index. SQLite is part of Python, so nothing has to be installed.

**Rules:** a change is whole or not at all. The same checks as for the text file, but only what is near the change is looked at. The proof: random changes to both must always leave the same library.

**Also:** the editor opens big libraries in a time that grows with their size and not with its square.

**After SQLite:** TypeDB and HyperGraphDB are tried; what came out is written in the work log.
