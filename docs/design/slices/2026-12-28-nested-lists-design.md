# Files as lists in lists (step 39) — design

**In one sentence:** HTML, YAML and JSON files open as rows that fold, and exactly the chosen rows can be copied, with the right indentation.

**From the approved plan:** "open HTML, YAML and JSON as lists in lists; copy only the chosen rows, with indentation". Changing rows is step 40, Python, JavaScript and CSS files are step 41.

## Opening

- Right-click on a card → *Open as nested list*. In the text editor the button *List* shows the same text as a list, and *Text* leads back. The place is kept both ways.
- The window remembers for each file which of the two was used last, and a double-click opens that one.
- It is the same text with the same unsaved changes, only seen differently. In this step the list itself changes nothing.

## Rows

| Piece | Row |
|---|---|
| element | its name, its attributes, and its words when it holds nothing else |
| pair | name and value; how many rows are in it |
| item | `–` and its value |
| text, comment | the words, in one line |

Attributes have no rows of their own; they stand in the row of their element. CSS and JavaScript inside a page have rows.
A long file opens with only its first levels unfolded.

## Choosing

- A click chooses a row **with everything in it**, and all of that is coloured. What is coloured is what is copied.
- Ctrl+click adds a row or takes it out, with everything in it. Shift+click chooses up to there.
- *Only this row* in the menu leaves out what is in it.
- Arrows move, left and right fold and unfold, Ctrl+A takes everything, Ctrl+F searches.

## Copying (`hypergraph_library/choosing.py`)

- What is complete is copied letter by letter as it stands in the file.
- Where rows are left out, the others keep the room and the line breaks that stood before them. JSON gets its commas right.
- A row whose surrounding row is left out moves out by that much. So the copy begins at the left edge.

## Approaches

1. **Third look of the text editor (chosen).** Saving, drafts, undo and changes by other programs already work there.
2. A window of its own: all of that twice, and two truths for one file.
3. Cards on the canvas for each piece: that is step 42, and too much for reading a file.
