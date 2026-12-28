# Rich notes, written directly on the card (step 32) — design

**In one sentence:** double-click a note and write on the card itself; headings, bold words, lists and boxes to tick look the way they will stay.

**From the approved plan:** "write rich notes directly on the card"; "rich notes are saved as Markdown".

## What it does

- **Double-click a note** to write in it, at the place that was clicked. A new note is ready for typing at once.
- **Esc, or a click beside the card,** ends the writing and saves. One Ctrl+Z on the canvas takes the whole edit back.
- While writing, the bar above the canvas has *Done, Undo, Redo, Bold, Italic, Strike, Code, Heading, List, Numbers, Tasks, Quote, Link*.
- **The signs of Markdown are hidden.** They show only where the cursor touches them, so they can be changed.

| Key | What it does |
|---|---|
| Ctrl+B, Ctrl+I, Ctrl+K | bold, italic, link |
| `# `, `- `, `1. `, `[ ] ` after `- `, `> ` at the beginning of a line | heading, list, numbers, box to tick, quote |
| Enter in a list | the next item; on an empty item, the end of the list |
| Tab, Shift+Tab in a list | one level in, one level out |
| Backspace at the beginning of an item or a heading | an ordinary line |
| a click on a box | ticks it, or takes the tick away |

## Rules

- **What is typed stays as it is typed.** The note is saved as Markdown text; nothing is rewritten.
- **Each line of the text is a line on the card.** Ordinary Markdown joins lines into paragraphs, but notes that were written before must not change their shape.
- **Nothing gets lost.** Unsaved words are kept as a draft every two seconds. When a note cannot be saved, its words wait for the next time it is opened.
- A click must not move the words under the pointer. So signs appear only a moment after the click.
- When a card is too small to read, the view comes nearer first.
- A long note scrolls in its card. The card keeps the size the user gave it.

## Approach

| Way | For | Against |
|---|---|---|
| **Markdown text, drawn richly, signs hidden away from the cursor (chosen)** | the text is always the truth; nothing is converted; the editor of step 30 is used again | signs appear and vanish at the cursor |
| A document of formatted pieces, turned into Markdown when saving | no signs at all | what cannot be turned back gets lost |
| Source at the left, result at the right | simple | not "directly on the card" |

## Not in this step

Tables and pictures in notes, following links with a click, notes in the list and the table (there the old window is used), automatic size of the card.
