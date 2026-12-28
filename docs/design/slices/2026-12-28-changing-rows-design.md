# Changing rows (step 40) — design

**In one sentence:** the nested list of an HTML, YAML or JSON file can be changed row by row, and the text around stays as it is.

**From the approved plan:** "change, add and move rows; HTML attributes with suggestions". Python, JavaScript and CSS, also inside a page, are step 41.

## What one can do

| Do this | What happens |
|---|---|
| Enter, or *Change* in the menu | the row becomes a line in which you type; Enter keeps it, Esc does not |
| Ctrl+Enter | a new row below; with Shift inside the row |
| Alt+↑ ↓ | moves the chosen rows among their neighbours |
| Alt+→ ← | moves them into the row above, or out |
| pulling chosen rows with the mouse | a line or a frame shows where they go |
| Delete, Ctrl+X, Ctrl+V | takes rows out, cuts them, puts copied rows in below |

Nothing is written before Ctrl+S, and every change is one step of Ctrl+Z, in the same buffer as the text. As with typing, nothing has to be unlocked.

## What one types

- **HTML:** the tag as it stands in the file, `<li class="big">Home`. The closing tag follows by itself.
- **JSON:** `name: shop` is enough; quotes are added where they are missing.
- **YAML:** `name: shop`, or only the value of an item.
- A row that holds others offers only its own part: the tag, or the name.
- A row whose words go over several lines is changed as text.

## Suggestions (HTML)

Below the line stand up to eight words: names of elements, attributes that fit the element, and values: the usual ones, and the classes and ids of this page and of its styles. Tab takes one, the arrows choose.

## Safety

The new text is taken apart before it is accepted. It is refused, with the reason in words, when more lines are broken than before, when the row would become something else or land somewhere else, or when JSON is no JSON any more.
A comment at the end of a line goes along with its row.

## Parts

- `hypergraph_library/arranging.py`: change, insert, take out and move pieces. Gives the new text and where the piece is now.
- `hypergraph_library/html_words.py`: the suggestions.
- `row_line.py` in the editor: the line in which one types.

## Approaches

1. **Type in the row itself (chosen).** Hands stay on the keyboard, and the line looks like the file.
2. A form with one field per attribute: more clicks for the usual small change, and a second way to write HTML.
3. Free typing in the whole list: then rows and text could disagree in between.
