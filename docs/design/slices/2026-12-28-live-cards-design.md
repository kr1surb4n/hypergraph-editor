# Live cards and values (step 13) — design

**In one sentence:** right-click a script → *Run*, and its card shows what it said last; a group can carry values that notes and scripts inside it use.

It follows 10.7 and the part on environments in `docs/history/origins/2026-10-30-hypergraph-workbench-design.md`.

## Approaches

| | Way | Result |
|---|---|---|
| chosen | A script is a file card with one more look, "Latest output"; the canvas saves only how often it runs | the same card shows source text or output; no new kind of thing |
| – | A card that holds a typed command | a canvas from somebody else could carry commands nobody can see; can follow later |
| – | Save the last output | it is old at once and fills every comparison of versions with noise |

## Running

- **Nothing starts by itself.** Opening, reloading or merging a canvas starts no program, also when it says "every 5 seconds". Only *Run* does, on that card, in that window. Leaving or reloading the canvas ends it, as it locks files again.
- A script is a file with `#!` in its first line, or one that ends in `.py`, `.sh` or `.bash`. It runs in its own folder, without input.
- *Run every…* repeats. The next run waits for the one before it.
- *Stop* asks the program and everything it started to end, and forces it after two seconds. Closing the window does the same.
- The card shows the time, how it ended, and the beginning of the output; after an error the end of it. *Whole output…* lists the last 64 KB.
- Links to scripts do not run: go to the source for that.

## Values

- A group has lines of `name = value`. The innermost group that knows a name decides.
- In notes `${name}` shows the value; a name nobody knows stays as it was typed. Editing shows what was typed.
- Scripts get the values as environment variables. Names that decide which program runs or what it loads (`PATH`, `LD_…`, `PYTHON…` and the like) are refused, because a canvas can come from somebody else.
- A linked note uses the values of the place where the link is.

## Not in this step

Values in portal targets and names, own forms such as gauges, typed commands, input to programs.
