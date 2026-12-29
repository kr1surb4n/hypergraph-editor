# Scrolling inside a card (step 53)

Design: `docs/design/slices/2026-12-29-scrolling-design.md`.

**Done:** a switch on each card, saved with the canvas. `scrolling.py` knows where one is; that belongs to the window and is not saved. For a card that scrolls much more of the file is read, in the background.

**Decisions:** off at first, because the wheel zooms the canvas everywhere else. Code keeps its long lines, and tables show all columns. The output of programs does not scroll: it shows its end, like a terminal.

**Found on the way:** laying out a table of 5000 rows and 20 columns took 3.2 seconds and would have stopped the window; now it takes 0.3. 20,000 lines of text take 0.5 seconds, once for each width.

**Checks:** all tests, among them the real wheel; a picture with a database, a table, code and a note.

## Summary

**Step 53 is done: you can scroll inside a card, and its shape stays as it is.**

1. Show the contents of a file: right-click → *Represent as…* → *Preview*.
2. Right-click → *Scroll its contents*. The same entry turns it off again.
3. Wheel: down and up. Shift + wheel: to the side. Ctrl + wheel: zoom. The bars can be dragged.

It works for text, code, tables, SQLite databases, bytes and notes. For a database, `PgDn` shows the next table; up to 5000 rows of each can be scrolled.

Next: try it on your SQLite file.
