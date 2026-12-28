# Live cards and values — 2026-12-28

**Asked:** step 13.

- `runner.py` runs scripts beside the window; the look *Latest output* shows what they said. The canvas saves how often a script runs, never what it said.
- `values.py`: groups carry `name = value`; notes and scripts inside use them, the innermost group first.
- Nothing starts by itself. Only *Run* and *Run every…* start a script, in that window, until the canvas is left. This is my own call, in the spirit of the lock on real files.

**Found on the way**

- After a mistake the values dialog came back without the keyboard. It stays open now and says what is wrong inside.
- When the whole window is killed or loses its screen, it cannot end its scripts any more. Written down in `PROJECT_STATE.md`.

## Summary, 2026-12-28 01:58: Hypergraph: step 13, live cards and values

Step 13 is done: right-click a script, "Run", and its card shows what it said last.

cd /home/kris/00___Castle/70__WorkShops/hypergraph-v2 && ./tasks.sh run ~/some/folder

What works now:
- Scripts (.py, .sh, .bash, or a first line with #!) show their output, the time, and "ok" or the error.
- "Run every…" repeats a script after so many seconds. "Stop" ends it together with what it started.
- "Whole output…" shows more than fits on the card.
- Groups carry values: right-click a frame, "Values…", then for example place = Garden. Notes inside use ${place}, scripts use $place.
- Menus that are longer than the window scroll.

Things to know:
- A script runs as you and can change or delete your files. The lock on cards does not hold it back.
- If the window crashes, a script it was running goes on.
- Not built: typing a command by hand, input to a running program, values in names and portal targets.

One rule I added myself: nothing starts by itself. A canvas remembers "every 5 seconds", but after opening or reloading you press Run again. It is rule 11 in docs/PROJECT.md, marked as not yet confirmed by you.

All 783 tests pass and everything is committed. 48 of 74 features work now, 8 more partly.

Next: tell me whether rule 11 is right for you: should scripts always wait for Run after opening a canvas?
After that: step 14, turn a group into a real folder. Say "start step 14".
