# The library begins (step 33)

Design: `docs/design/slices/2026-12-28-library-begins-design.md`.

**Done:** a new package `hypergraph_library` (model, rules, store, library) that never imports the editor. The editor takes a canvas apart when saving and puts it together when reading (`two_files.py`), so commands, undo, merging of windows and drawing did not change. `names.py` holds what `relations.py` and the saving both need.

**Found on the way:** the window tests that "ended without a message" in step 31 crashed with signal 11, because the test helper called `get_all_items` before the window was made. It happened every time when another window was still on the same screen. The code before this step crashed in the same way; since the repair four runs at once pass.

**Checks:** three windows and one other program writing at once: 210 relations and groups, none lost. The program before this step refuses the new file instead of losing relations. 600 notes, 150 groups and 600 relations: reading 12 → 13 ms, saving 6 → 10 ms.

## Summary

**Step 33 is done: relations and groups now live in a library of their own.** The editor looks and works as before. Restart it to get the new version, and close any older window first.

What is different on the disk:

| File in `.canvas/` | Holds |
|---|---|
| `hypergraph.json` (new) | what is joined: relations, groups, and the names of the joined things; one readable line for each |
| `shell_canvas.json` | cards and notes, and where everything lies |

- **Your old canvases keep opening.** Looking changes nothing. The first save moves the relations over and keeps the old file as `shell_canvas.v4.json`.
- **Other programs can join in.** A Python program can add a relation in three lines, and the arrow shows up in the open window. The example is in `src/hypergraph_library/README.md`.
- **A damaged library hides no cards.** The editor says what is wrong and keeps the damaged file under another name.
- **An older version of the editor cannot read a canvas with relations any more.** It says so and shows only the files of the folder. If you change something there, it first keeps the new canvas file under another name.

I also found out why two window tests ended without a message in step 31. The test helper asked for the widgets before the window was ready, and that crashed the program under test. The app itself was not at fault, and the helper is repaired.

Checks:

- All 1311 tests pass.
- Three windows and another program wrote to one folder at the same time, and nothing was lost.
- The old and the new version read the two canvases saved in the project the same way.
- Saving 1350 cards and relations takes 10 milliseconds; it was 6.

Everything is committed. 15 of 32 steps done. Step 34 lets you relate things on two canvases.

Next: say "start step 34".
