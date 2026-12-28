# Changing rows (step 40)

Design: `docs/design/slices/2026-12-28-changing-rows-design.md`.

**Done:** `arranging.py` and `html_words.py` in the library, `row_line.py` in the editor. The list changes the same buffer as the text, so saving, drafts and undo needed nothing new.

**Found with real files:** commas at the beginning of a line were lost when copying. The header of a YAML file (`%YAML`, `---`) vanished with its neighbour. A YAML reference could be moved before the row it refers to; that is refused now. Pulling right after a click counted as a double-click and did nothing.

**Checks:** `./tasks.sh test`: 1541 passed. Random moves: 2937 of 2939 accepted ones right; the 2 others are in an ordered map (`!!omap`) of an example file. Random use of the editor: 6565 sessions, no crash, undo led back each time.

## Summary

**Try it: open an HTML, YAML or JSON card as a nested list, click a row and press Enter.** Step 40 is done: you can now change, add, move and take out rows.

1. **Change:** Enter opens the row. Type, then Enter keeps it and Esc does not.
2. **Add:** Ctrl+Enter makes a new row below, Ctrl+Shift+Enter one inside.
3. **Move:** Alt+↑ ↓ moves the chosen rows, Alt+→ ← moves them into the row above or out. You can also pull chosen rows with the mouse; a line or a frame shows where they go.
4. **Take out:** Delete, or Ctrl+X to cut. Ctrl+V puts copied rows in below.

All of this is in the right-click menu too. Nothing is written before Ctrl+S, and Ctrl+Z takes each step back.

What helps while you type:

- **HTML suggestions:** names of elements, fitting attributes and usual values, and the classes and ids of that page. Tab takes the marked one, ↑ ↓ mark another. The closing tag follows by itself.
- **JSON:** `name: shop` is enough. Quotes and commas are added.
- **Safety:** what would break the file is refused, and the line at the bottom says why.

How I checked it:

- All 1541 tests pass, some of them in the real window.
- I moved random rows in real files from this computer. 2937 of 2939 moves kept everything and left a readable file. The other 2 are in one YAML example file with a rare kind of list.
- 6565 random sessions of keys, typing and mouse ran without a crash, and undo always led back to the first text.

Things to know:

- CSS and JavaScript inside a page cannot be changed in the list yet; the list says so. That is step 41.
- Rows with several lines, such as long texts, are changed with the button *Text*.
- Only HTML has suggestions so far.

Everything is committed. 22 of 32 steps done. Step 41 does the same for Python, JavaScript and CSS, with blocks you move as in Scratch.

Next: say "start step 41".
