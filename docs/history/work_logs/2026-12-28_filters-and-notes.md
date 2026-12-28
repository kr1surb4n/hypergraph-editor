# Filters on the arrow, notes and files in pipes (step 24) — 2026-12-28

**Asked:** "start step 24".

**Design:** `docs/design/slices/2026-12-28-filters-and-notes-design.md`. Tests were written first and seen failing. `test_stop_repeating` waited for one card but asked about both; now it waits for both.

## Summary

**Step 24 is done: arrows can filter, and notes and files can take part in pipes.** Try it:

1. Click a text file, then Ctrl+click a note.
2. Press **R** and type `| sort`.
3. Right-click the arrow's word → **Run 2 connected cards**.

The note shows the sorted lines below its own words.

- **Filter on the arrow:** `| grep error` lets only those lines through. Any command that reads and writes works. Double-click the arrow's word to change it.
- **A note or a file can start a flow:** a note sends its words, a file sends its contents.
- **A note can be the screen:** it shows the latest lines that arrive. They are never saved, and your own words stay.
- **Run and stop from the arrow:** its menu has both now, as every card in the flow does.
- **A failed filter turns its arrow orange.** Right-click it → *Whole output…* shows the reason.

Three rules to know:

- A note in the middle of a chain passes on what arrives, not its own words.
- A file can't receive. Use a command such as `tee result.txt` to write one; the app tells you this if you try.
- A file that is a script is run, not sent.

All 937 tests pass, and everything is committed. One of last step's pipe tests failed about once in 30 runs because it didn't wait long enough. It is fixed, and 40 repeated runs passed.

6 of 32 steps done. Next is step 25: let a flow run continuously and see on the arrows what passes.

Next: say "start step 25".
