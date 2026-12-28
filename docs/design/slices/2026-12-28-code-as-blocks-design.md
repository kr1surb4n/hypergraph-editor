# Code as blocks (step 41) — design

**In one sentence:** Python, JavaScript and CSS open as nested lists too, also inside a page, and whole blocks move as in Scratch.

**From the approved plan:** "do the same with Python, JavaScript and CSS, moving blocks as in Scratch".

## What one sees

- A row says the first line of a block as it stands in the code, in its colours: `def open(self)`, `if (a)`, `.big`.
- A coloured band at the left goes along everything that belongs to a block, so one sees where it begins and ends: definitions, conditions, loops, styles.
- `else`, `except`, `case` are rows of their own in the block to which they belong.

## What one can do

Everything from step 40. In addition:

- A block moves with all that is in it, and is moved in or out as far as its new place needs. Words in long strings keep their spaces.
- Comments right above a row, and behind it in the same line, go along.
- Typing `if x` is enough: the sign at the end and an empty inside (`pass`, `{ }`) come by themselves. `else` typed in an `if` becomes its branch.
- A Python block from which the last row is taken gets `pass`.
- Functions and classes keep the empty lines that the others beside them have.
- Suggestions: words of the language, names used in the file, and in CSS properties and their usual values.

## Safety

As in step 40, and Python must still be readable for Python itself. A row in one line with others (`a; b`) is changed as text.

## Parts

`hypergraph_library/blocks.py` puts rows into code; `arranging.py` decides who does it. `code_words.py` suggests. A piece of code knows two more places: its first line (`head`) and its inside (`inside`).

## Approaches

1. **Rows with bands (chosen).** The list, its keys and its safety stay the same for all six languages.
2. Drawn puzzle blocks as in Scratch itself: pretty, but a function of 40 lines fills three screens.
3. Moving lines as text: easy, but it breaks indentation and leaves halves behind.
