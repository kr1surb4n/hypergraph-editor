# Rich notes, written on the card (step 32) — 2026-12-28

**Asked:** "start step 32".

**Design:** `docs/design/slices/2026-12-28-rich-notes-design.md`. The unit tests were written first and seen failing. `note_lines.py` keeps for every piece of a line its place in the text, so signs can be hidden while cursor and mouse still find the right letter. After a click the signs wait 0.4 seconds, or the words would move away before a double-click.

**Found on the way:** the note was drawn twice while it was written; *Bold* on several selected lines, inside several bold words, or right behind them added signs instead of taking them away; `***both***` was read wrongly in previews too. `xdotool type "- one"` types nothing without `--` before the text. Drawing measured the same words in every frame; widths of short texts are now remembered.

**Tried in the window:** far away, wheel beside the card, letters bigger while writing, the note removed by another window while it was written, the window killed.

## Summary

**Step 32 is done: you write notes directly on the card, with headings, bold words, lists and boxes to tick.** Start the editor again, then:

1. Double-click a note, or add a new one.
2. Write.
3. Press **Esc**, or click beside the card. That saves the note.

| Type or press | What you get |
|---|---|
| `# ` at the beginning of a line | a heading |
| `- ` or `1. ` | a list; Enter makes the next item, Enter on an empty item ends it |
| `- [ ] ` | a box to tick; while you write, a click ticks it |
| Ctrl+B, Ctrl+I, Ctrl+K | bold, italic, a link |
| Tab, Shift+Tab in a list | one level in, one level out |

The buttons above the canvas do the same, and also strike, code and quote.

Good to know:

- Notes are saved as Markdown. Its signs are hidden, and show only where the cursor touches them.
- Your old notes keep their lines. If one contains signs like `# ` or `**`, it now looks different; the text itself is unchanged.
- One Ctrl+Z on the canvas takes the whole edit back.
- If the program crashes, your words are there when you open the note again. I tried this by killing the window. At most the last two seconds are missing.
- A card that is too small to read comes nearer when you open it.

Not there yet: tables and pictures in notes, and opening a link with a click. In the list and the table, notes still open in the small window.

A canvas full of notes also draws faster than before: 15 instead of 27 milliseconds for 600 notes.

All 1264 tests pass, and everything is committed.

14 of 32 steps done, and with that part C (files and texts) is complete. Next is step 33: relations and groups move into the library. You will see no difference in the editor; it is the ground for relations between two canvases in step 34.

Next: say "start step 33".
