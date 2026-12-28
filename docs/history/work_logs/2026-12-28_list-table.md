# List and table — 2026-12-28

**Asked:** step 12.

- `rows.py` lays the same scene out as rows, so clicking, menus, undo, search and sharing between windows needed no second version.
- New: L and T, the buttons *List* and *Table*, `--list` and `--table` on the command line. C always leads to the canvas.
- The menu of an empty place offers every perspective, here and in a new window.

**Checked beyond the tests:** 2,500 random rounds of 80 steps in two windows that went through all four perspectives and in and out of groups. With 3,000 files the list draws in about 25 ms and the table in about 65 ms.

**Found on the way**

- The pictures showed cut-off dates and short notes that said the same in two columns. Both are fixed and tested.
- `test_exchange_through_the_menu` timed out once while the random rounds ran beside the window tests, and passed on its own. Run heavy checks after the window tests.
