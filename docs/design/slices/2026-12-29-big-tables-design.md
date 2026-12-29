# All rows of a database (step 60)

**Goal:** scroll through every row and every column of an SQLite table, however many there are.

- A card with *Scroll its contents* knows how many rows its table has, but reads only the 200 around the place that is seen, in the background. So a table with millions of rows opens as quickly as a small one.
- The names of the columns stay at the top, and the numbers of the rows at the left.
- A column is as wide as its longest cell among the first and last 200 rows, at most 360. Longer cells end with "…".
- The other tables are a page further, as before (*PgDn*). Without scrolling nothing changes.
- The file is still only read, and never locked.
