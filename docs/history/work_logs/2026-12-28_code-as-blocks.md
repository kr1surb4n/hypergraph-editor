# Code as blocks (step 41)

Design: `docs/design/slices/2026-12-28-code-as-blocks-design.md`.

**Done:** `blocks.py` puts rows into code, `code_words.py` suggests, `arranging.py` decides who does it. Pieces of code know their first line (`head`) and their inside. `else if` is one branch now.

**Found on the way:** closing brackets between rows vanished with their neighbour, so whatever is no piece itself is now always kept. Strings over several lines keep their spaces when a block moves. A Python block that would be empty gets `pass`. A block was wrongly refused when a comment stood behind its first line.

**Checks:** `./tasks.sh test`: 1560 passed. Random moves in real files: Python 2841, JavaScript 8553, CSS 1216, all with the same statements before and after. Random use of the editor with code files: 1980 sessions without a crash, undo led back each time.

## Summary

**Step 41 is done: Python, JavaScript and CSS open as blocks that you move as in Scratch.** Right-click a code card → *Open as nested list*.

- **Coloured bands** at the left show where a block begins and ends: functions blue, classes violet, conditions amber, loops green.
- **Pull a block** with the mouse, or use Alt+arrows. It takes its inside and the comments above it along, and the indentation follows by itself.
- **Typing `if x` is enough.** The colon or brackets and an empty inside come by themselves. `else` typed inside an `if` becomes its branch.
- **Suggestions:** names from the file, words of the language, and CSS properties with usual values. Tab takes one.
- **Inside a page:** styles and scripts of an HTML file can be changed the same way now.

How I checked it: all 1560 tests pass. 12,610 random moves in real code files kept every statement, and Python could still read each changed Python file.

Things to know:

- Several statements in one line (`a; b`) and rows of several lines are changed with the button *Text*.
- A move that would break the code is refused, and the line at the bottom says why.
