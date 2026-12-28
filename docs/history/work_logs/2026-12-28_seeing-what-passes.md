# Continuous flows, and seeing what passes (step 25) — 2026-12-28

**Asked:** "start step 24" twice, which was done already; asked back, the user chose "Start step 25".

**Design:** `docs/design/slices/2026-12-28-seeing-what-passes-design.md`. Tests were written first and seen failing. A picture of a running flow showed that `grep` held its lines back; `stdbuf -oL` solves it. The flow tests were repeated 32 times, four at once, without a failure.

## Summary

**Step 25 is done: flows can run on and on, and the arrows show what passes.** Try it:

1. Add the command `while sleep 1; do date; done`, and a note.
2. Click the command, Ctrl+click the note, press **R** and choose `|`.
3. Right-click the command → **Run 2 connected cards**.

The arrow counts up, for example `12 lines · ` and the latest line.

- **On the arrow:** how many lines went through, and the last one. The arrow is thicker while its flow runs. Right-click it → *What passed…* lists the latest lines.
- **Repeat a whole flow:** *Run every…* is now on every card and arrow of a flow, even one without a script. The last result stays visible until the new one arrives.
- **Stop everything:** the bottom line says how many cards are running, even those out of sight. Right-click an empty place → *Stop everything that runs*.
- **Running cards show their newest lines.** Before, an endless program looked frozen on its first lines.

I also fixed a trap in slow flows: `grep`, `sed` and similar programs held their lines back, so an arrow said "nothing yet" for a long time. Their lines now come at once. `awk` can still do this on your computer; write `awk -W interactive` there.

Not there yet: running a flow again by itself when a file or note changes.

All 958 tests pass, and everything is committed.

7 of 32 steps done. Next is step 26: show output as a number, a bar or a line over time, which makes a system monitor on a canvas.

Next: say "start step 26".
