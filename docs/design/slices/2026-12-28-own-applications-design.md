# Build your own application (step 50)

**Goal:** somebody who never heard of hypergraphs builds a small program in ten minutes, in the language they know, and sees its things in the editor.

**In Python:** one class, `Hypergraph(folder)`, with everyday words. Things are called by their names; ids are looked after.

- `join("Paint", "waits for", "Buy paint")` – any number of ends; the same sentence twice is one relation;
- `find(about=…, word=…)`, `get(id)`, `things()`; `group(name, things)`;
- `take_out(relation)`, `forget(thing)`;
- `change(join=[…], take_out=[…])` – several at once, all or nothing;
- `watch()` – gives what came and what went, as it happens.

A relation can be an end itself. A name that is a file of the folder means this file.

**In every other language:** `hypergraph talk FOLDER` runs beside the program. One question is one line of JSON, and so is each answer, with the same words as in Python. No port is opened, and nothing has to be installed but Python. `examples/hypergraph.mjs` shows it for JavaScript.

**Examples:** a to-do list whose tasks wait for each other, a program that tells changes, a cook book in JavaScript, and a shell script.

**Alone:** `./tasks.sh library` makes a package of the library without the editor. It needs no other package.

**In the editor:** things that a program wrote have no card yet. The line at the bottom says how many, and the canvas menu shows them as notes, arranged along their relations. The 3D picture and the analysis know them too.

**Not in it:** a server for the web. Everything stays on this computer and in this folder.
