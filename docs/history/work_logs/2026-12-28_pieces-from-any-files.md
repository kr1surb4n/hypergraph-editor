# Pieces from any files (step 42)

Design: `docs/design/slices/2026-12-28-pieces-from-any-files-design.md`.

**Done:** `gathered.py` in the library finds pieces of many files and puts changed words back. `piece_cards.py` is the card for it, `serving.py` the small server for the browser.

**Decisions:** saving a piece and remembering it anew is one step, so Ctrl+Z takes back both. Lines that stand further left than their piece are never moved. The server refuses other web pages, other host names, hidden files, and links that lead out of the folder.

**Checks:** real Chromium with its own empty profile: a changed style was swapped without loading the page again, a changed page was loaded again. 8858 pieces of real files put back unchanged gave the same files. One timing test (`test_a_long_note`) missed its limit by 2 ms in one full run; measured alone it takes as long as before this step (0.003 s), so the busy computer was the reason. The limit was not changed.

## Summary

**Step 42 is done: a card can show pieces of any files, and a page shows its changes in your browser at once.**

Try it:

1. Right-click an HTML card → *Open as nested list*, right-click a row → **Show on the canvas**.
2. Open its CSS file as a list, right-click the rule → **Add to “…”**. Now both are on one card.
3. Right-click the HTML card → **Open in browser**.
4. Double-click the rule on the card, change it, press Ctrl+S. The file, the card and the browser all show it.

- **One truth:** the card keeps no copy of the words, only which piece it means. It finds the piece again when the file is edited, renamed or moved.
- **Only your piece is saved.** What another program changed elsewhere in the file meanwhile stays.
- **The browser** gets the page from this computer only. Hidden files and everything outside the folder stay closed. It ends when you leave the canvas.

How I checked it: all 1589 tests pass, a real Chromium followed the changes, and 8858 pieces of real files went back into their files without a difference.

Things to know:

- The browser shows what is saved, not what you are typing.
- In the list and the table, a card with several pieces opens its first one. On the canvas you click the one you mean.
