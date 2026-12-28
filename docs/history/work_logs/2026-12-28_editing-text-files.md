# Editing text files (step 30) — 2026-12-28

**Asked:** "start step 30".

**Design:** `docs/design/slices/2026-12-28-editing-text-files-design.md`. Tests were written first and seen failing. Letters are caught by two hidden fields that take turns, because DearPyGUI does not empty a field that is in use; after Esc a field still counts as focused but no longer listens, so `is_item_active` decides. Found on the way: a letter typed after a paste was undone together with it; Pillow's measuring fails on U+2029, U+0085 and four others (`_text_width` now counts them as spaces). Trials: a 5 MB file with 170,000 lines reacts at once, a single line of 3 million Polish letters takes half a second for each typed letter. In window tests Polish letters need `setxkbmap pl`, and Enter has to be sent as a key.

## Summary

**Step 30 is done: you can edit text files in the app.** Start the editor again to get it, then:

1. Double-click a text file, or right-click → *Edit text*.
2. Type. Press **Ctrl+S** to save.
3. Press **Esc** to go back to the canvas.

| Keys | What they do |
|---|---|
| arrows, Home, End, PgUp, PgDn | move; with Ctrl by words, or to the beginning and end |
| the same with Shift, dragging, double-click, Ctrl+A | select |
| Ctrl+C, Ctrl+X, Ctrl+V | copy, cut, paste |
| Ctrl+Z, Ctrl+Y | undo, redo, word by word |
| Ctrl+F, then Enter or Shift+Enter | search, then next or previous |

**Your words are safe:**

- Closing with unsaved words asks: *Go on writing*, *Throw away*, or *Save and close*.
- If the window closes or crashes, the words are there when you open the file again. At most the last two seconds are missing after a crash.
- Ctrl+Z on the canvas takes back the last save.
- If another program changed the file, Ctrl+S asks before it writes over that.

Good to know:

- The text takes the place of the canvas while you edit. Writing directly on the card comes for notes in step 32.
- Everything is in one colour. Colours, line numbers and indenting come in step 31.
- Files up to 5 MB can be edited. There is search, but no replace.
- A file that you see through a link to another canvas is edited on its own canvas.
- Unsaved words are kept in the hidden folder `.canvas/drafts` until you save them or throw them away.

I changed 8,246 copies of real files at random and took everything back: each one was the same as before, byte for byte. This also found an older fault: a note with a rare "new paragraph" sign, as copied from some web pages, stopped the drawing. That is fixed.

All 1177 tests pass, and everything is committed.

12 of 32 steps done. Next is step 31: coloured code with line numbers and indenting.

Next: say "start step 31".
