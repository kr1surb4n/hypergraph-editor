# Big hypergraphs in a database (step 48)

Design: `docs/design/slices/2026-12-28-big-libraries-design.md`.

**Done:** `database.py` keeps the same records as the text file in SQLite, with tables to find them fast; `Library` takes the database when there is one. New command `hypergraph store`, and an entry in the canvas menu. The canvas reader no longer searches all cards for each card.

**Decisions:** the text file stays the default, because it can be read and compared. When both files are there, the database counts, so a crash while moving loses nothing. A change checks only what is near it. SQLite's journal is the simple one, so that the library stays one file.

**Found on the way:** opening a canvas took time with the square of its size (20,000 relations: 5.6 s, now 0.5 s; 100,000: 2.8 s). Two quick changes of a database look the same from outside, so its own count of changes is read as well. A message about a circle named relations that were only built on it.

**Tried after SQLite** (30,000 things and 30,000 relations with 2 to 5 ends, in containers, which are removed again):

- TypeDB (current image; For more information, try '--help'.): things 1.6 s, relations 7.8 s, 20 changes 0.08 s, 20 questions 0.02 s. Relations on relations work. The ends of a relation have no order, so ours would need roles or numbers. It needs a running server.
- HyperGraphDB 1.3 (from its own site): things 1.4 s, relations 1.0 s, 20 questions 0.002 s. Relations on relations and the order of the ends work. On Java 17 it starts only with three --add-opens switches. No package for Python was found.
- SQLite as built in here: things and relations 0.9 s, 20 changes 0.009 s, 20 questions 0.010 s. With 100,000: 3.0 s, 0.009 s, 0.009 s.

The times are one run each, on this computer; HyperGraphDB and TypeDB were asked in their own way, so they show the size of things and are no contest.

**Checks:** 3281 random series of changes and lines, text file and database compared after each step. Four programs writing at the same time lose nothing. Reading while the library moves back and forth never fails.

## Summary

**Step 48 is done: a library with 100,000 relations now answers and changes in about half a thousandth of a second.** As a text file, one change took a full second.

- **Right-click the canvas → *Keep the relations in a database*.** The entry appears from 2000 relations on. *Keep the relations as text* leads back.
- **Nothing gets lost:** the old file stays in `.canvas` under another name.
- **Everything else works as before:** undo, other windows, other programs, the commands. In a terminal it is `hypergraph store database` and `hypergraph store text`.
- **Big canvases open faster:** 20,000 relations took 5.6 seconds, now 0.5.

The database is SQLite. It is one file and is part of Python, so there is nothing to install.

I also tried two hypergraph databases:

| | fits our relations | what it costs | relations written, 30,000 |
|---|---|---|---|
| SQLite (built in) | yes | nothing | 0.9 s, things included |
| TypeDB | yes, but it forgets the order of the ends | an own server must run | 7.8 s |
| HyperGraphDB | yes, with the order | needs Java and special switches, no Python | 1.0 s |

My decision: SQLite stays the only one for now, because neither of the others would make anything better for you. If many people ever have to work on one hypergraph at the same time, TypeDB comes next.

How I checked it: all 1766 tests pass, and 3281 long random series of changes gave the same result in the text file and in the database.
