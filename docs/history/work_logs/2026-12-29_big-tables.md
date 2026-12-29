# All rows of a database (step 60)

Design: `docs/design/slices/2026-12-29-big-tables-design.md`.

**Done:** a scrolling card asks the shelf for portions of 200 rows. The shelf reads them in the background and forgets them when the file changes, as with every other page.

**Decisions:** a row is found by its number, so the bar goes to the same place as the rows. In a very big table the last rows take longer, about 0.07 seconds at 3,000,000.

**Checks:** a table with 100,000 rows and 22 columns from the first cell to the last one, a view, an empty table, a change of the file, and a picture of 3,000,000 rows.

## Summary

**Step 60 is done: you can scroll through every row and column of an SQLite table.**

1. Right-click the database → *Scroll its contents*.
2. *PgDn* goes to its next table.
3. Turn the wheel, or drag the bars at the right and at the bottom.

The names of the columns and the numbers of the rows stay in sight. Only the rows around the place that you see are read, so a table with 3,000,000 rows (258 MB) opened in 0.05 seconds.

Next: turn on *Scroll its contents* for your own database.
