# Editing text files (step 30) — design

**In one sentence:** double-click a text file, change it, press Ctrl+S.

**From the approved plan:** "edit text files: cursor, selection, copy, paste, undo, search". Decided there: Ctrl+S saves, Ctrl+Z on the canvas takes a save back, and editing text needs no unlocking. Deleting, moving and renaming stay locked.

## What it looks like

- *Edit text* in the menu of a file, or a double-click on it. The text takes the place of the canvas until it is closed; Esc leads back.
- The bar shows *Save, Undo, Redo, Find, Close*. The line below shows the name, line, column, and whether something is unsaved.
- Long lines go on in the next row. Ctrl + and Ctrl − size the letters.

| Keys | What they do |
|---|---|
| arrows, Home, End, PgUp, PgDn; with Ctrl by words, or to the beginning and end | move |
| the same with Shift, dragging, double-click, Ctrl+A | select |
| Ctrl+C, Ctrl+X, Ctrl+V | copy, cut, paste |
| Ctrl+Z, Ctrl+Shift+Z or Ctrl+Y | undo, redo, word by word |
| Ctrl+F, Enter or F3, Shift+Enter or Shift+F3 | search, next, previous |

## Nothing may get lost

- **A file stays exactly as it is, apart from what was changed:** its encoding, its kind of line breaks, its last line, its permissions. What cannot be kept exactly is not opened for editing (bytes, more than 5 MB).
- **Saving is one step:** a finished new version takes the place of the old one, so a crash leaves one of the two. A file with several names (hard links) is written in place instead.
- **Someone else changed the file meanwhile:** without own changes the new version is shown; with own changes Ctrl+S asks first. Even then Ctrl+Z on the canvas brings the other version back.
- **Closing with unsaved text asks:** save, throw away, or go on writing.
- **The window closes or crashes with unsaved text:** the text is kept in `.canvas/drafts` every two seconds and is there again when the file is opened. Ctrl+Z then shows the file as it is on the disk.

## Approach

| Way | For | Against |
|---|---|---|
| **Drawn by this program, letters caught by a hidden field (chosen)** | colours, line numbers (step 31) and rich notes (step 32) are possible | more to write |
| The input field of DearPyGUI | ready | one colour, no search, no line wrapping, no look at the cursor's place |
| Another editor in its own window | complete | leaves the canvas |

The parts that know no window: `text_files.py` (reading, saving, drafts), `text_buffer.py` (lines, cursor, undo), `text_view.py` (rows, scrolling, drawing), `text_editor.py` (what keys and mouse do).

## Not in this step

Colours, line numbers and indenting (31), search and replace, files on another canvas seen through a link (they are edited there), new files.
