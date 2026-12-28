# Files as nested lists (step 39)

Design: `docs/design/slices/2026-12-28-nested-lists-design.md`.

**Done:** `choosing.py` in the library copies chosen pieces; `piece_list.py` shows a text as rows; the text editor shows either the words or the list, with one buffer for both.

**Fixed from step 38:** an element that holds nothing (`<br>`, `<img>`) swallowed the comment behind it. A YAML comment further left counted as part of the piece above.

**Checks:** `./tasks.sh test`: 1497 passed. Random rows left out of real files, meaning compared with other parsers: HTML 4419 of 4419, JSON 8622 of 8625 (one file has a name twice), YAML 1651 of 1680 (two files with references, sets and merged maps). 24,886 rows: open 0.37 s, draw 0.7 ms, copy 0.03 s.

## Summary

**Try it: right-click an HTML, YAML or JSON card → *Open as nested list*.** Step 39 is done: the file opens as rows that fold, and you copy exactly the rows you choose.

1. Click a row. It is chosen together with everything in it, and all of that turns blue.
2. Ctrl+click a row inside it to leave that one out. Shift+click chooses up to there.
3. Press Ctrl+C. What is blue is what gets copied. The copy starts at the left edge, and JSON gets its commas right.

What else works:

- **Folding:** click `-` or `+`, double-click a row, or use the left and right arrows. A long file opens with only its first levels.
- **Switching:** the buttons *List* and *Text* show the same file both ways and keep your place. A double-click on the card opens the look you used last, until you close the window.
- **Finding:** Ctrl+F goes from row to row and opens what is folded.
- **Right-click on a row:** *Only this row, without what is in it*, fold or unfold everything.

How I checked it:

- All 1497 tests pass, some of them in the real window.
- I left random rows out of real files from this computer and compared what the copy means with what was chosen. HTML: all 4419 copies right. JSON: 8622 of 8625; the other 3 come from one file that has the same name twice, which my check cannot compare. YAML: 1651 of 1680; the other 29 come from two files with rare YAML.
- A page with 24,886 rows opens in 0.4 seconds.

Things to know:

- The list only shows and copies so far. Typing in it changes nothing and tells you to press *Text*.
- A YAML reference (`*name`) is copied as it stands. The place it points to comes along only if you choose it too.
- I also fixed two mistakes from step 38: comments after `<br>` and comments in YAML were counted as part of the wrong row.

Everything is committed. 21 of 32 steps done. In step 40 you change, add and move rows in the list, and HTML attributes get suggestions.

Next: say "start step 40".
