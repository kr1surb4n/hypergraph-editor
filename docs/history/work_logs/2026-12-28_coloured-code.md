# Coloured code (step 31) — 2026-12-28

**Asked:** "start step 31".

**Design:** `docs/design/slices/2026-12-28-coloured-code-design.md`. The unit tests were written first and seen failing. A helper process (`code_colours.py`) runs Pygments on the whole text; until it answers, `follow` moves the old colours along with each change. After 300 random changes the colours were the same as those of the whole text coloured anew.

**Found on the way:** `HiddenField.keep_focus` took the keyboard back while the mouse button was held, which cancelled the click on every button of the text bar. It now waits until the button is released (test seen failing first).

**Open:** two windows ended without a message in one full test run, with two of my own check scripts running beside it (`test_from_group_to_folder`, and the start of `test_the_table`). Not seen again. `tests/gui/harness.py` now reports the exit code; a negative number is a signal.

## Summary

**Step 31 is done: code opens in colour, with line numbers and help with indenting.** Start the editor again, then double-click a code file.

| Keys | What they do in code |
|---|---|
| Enter | the new line begins where the last one did, and one step deeper after `(`, `[`, `{`, or after `:` in Python and YAML |
| Tab, Shift+Tab | one step in, one step out; with several selected lines, all of them |
| Backspace at the beginning of a line | one step out |
| Home | the first letter of the line, then its very beginning |
| a click on a line number | selects the line |

The button *Plain* or *Code* above the text switches the look. Ordinary text and Markdown begin as plain.

**One fault from step 30 is fixed:** the buttons above the text (*Save*, *Undo*, *Redo*, *Find*, *Close*) did not react to the mouse; only the keys worked. I had tested only the keys. Now a test clicks every one of them.

Good to know:

- Colours of new words come a moment after you type them, so typing in a big file does not wait for them.
- Files up to 1 MB are coloured. Bigger ones still have line numbers and indenting.
- The step (tabs, or so many spaces) is taken from the file. The line below the text shows it.
- A file with everything in one very long line, such as packed JavaScript of 400 KB, reacts slowly: up to 0.4 seconds for a letter.

**One open point:** in one test run the program ended by itself twice, in tests that do not use the text editor. I could not make it happen again: three full runs and 144 more window starts went well. I don't know the cause. If it happens again in a test, the test now says how the program ended.

All 1207 tests pass, and everything is committed.

13 of 32 steps done. Next is step 32: write rich notes directly on the card, saved as Markdown.

Next: say "start step 32".
