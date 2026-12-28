# Perspectives of a project: design and plan

*Proposal, 2026-12-28. Waiting for the user's approval. Nothing of it is built.*

## What is wanted

You edit a whole software project (code, documents, tests, fixtures, diagrams) through small, quiet windows. Each window shows one useful side of it. Underneath, everything is joined in a hypergraph that you normally never see. Change one side, and only what really changed is written to the files; every other window and the browser follow.

## How it works

| Word | Meaning |
|---|---|
| **Piece** | The smallest thing you can edit: an HTML element, an attribute, a CSS rule, a function, a class, a paragraph, a value in YAML. A piece knows its file and its exact place in it. |
| **Card** | A hyperedge: it joins any number of pieces or other cards. A file card joins what is in the file, a group joins its members, a relation joins its ends. |
| **Perspective** | One window that picks some pieces and shows them in one form: page text, CSS rules, nested list, UML. |
| **Patch** | The smallest change of text that does what you asked: file, place, old text, new text. One edit can hold patches for several files and is undone as one. |

The way of one edit:

1. You change a piece in one window.
2. The program makes a patch and checks that the old text is still there. If not, it refuses and says why.
3. The patch is written to the files. Everything else in them stays as it was, letter for letter.
4. The other windows see the change on the disk, as they do today, and read only the changed files again.
5. The browser page gets the change too.

## Approaches

| | Good | Bad |
|---|---|---|
| **A. The files are the truth; pieces are read from them with exact places (chosen)** | Git and every other editor keep working; comments and spacing survive | a piece must be recognised again after the file changed |
| B. The hypergraph is the truth; files are written from it | simple inside | loses spacing and comments; other editors break it |
| C. Every perspective reads and writes files in its own way | quick to begin | nothing is really connected, which is the whole point |

For the editor: DearPyGUI's own text field shows one colour and one letter size, so it cannot do colours or rich text. The editor is therefore drawn by this program, like the canvas. A web editor inside the window would need a second window system.

## Tried out before writing this

- **Browse:** the question window is "modal", so it takes every click, also those meant for the file browser. With a normal window the browser takes the click.
- **Typing:** a hidden text field catches typed letters correctly, `zażółć {x}` included.
- **Pieces:** tree-sitter gives exact places in HTML, CSS, JavaScript, Python and YAML, also in broken HTML. 650 KB of Python took 0.06 seconds.

## Decisions in this proposal

1. **Sizes.** The title's letters grow with the card's height. Its width only decides where it is cut with `…`. The contents keep their own letter size: a bigger card shows more. Ctrl+wheel over a chosen card changes the letter size of its contents. This replaces "text grows with its box".
2. **Links to canvases** are small cards of their own. Click follows, dragging moves the card, right-click offers *Open in new window*. Folders and portals keep the double-click.
3. **Saving.** In the text editor with Ctrl+S, so half-typed code never reaches the disk. In lists, properties and diagrams with Enter. Ctrl+Z takes back both.
4. **Editing needs no unlocking**; opening the editor is on purpose. Deleting, moving and renaming real files stay locked, as rule 9 says.
5. **Deleting in a perspective** takes the thing out of that view only. *Delete from the project…* is a separate action that lists the files it changes and asks.
6. **No arrows on the canvas.** Relations show when you ask for them on one card. The flat graph on G is replaced by a 3D one, the only place where the whole hypergraph shows.
7. **The browser** is your own. The program serves the folder to this computer only, and only after you choose *Open in browser*. Changed HTML and CSS are exchanged in the open page; changed JavaScript reloads it.
8. **Rich notes** are saved as Markdown, so they stay readable text.
9. **UML begins with Python class diagrams.** Other languages and diagrams come later.
10. **New libraries:** tree-sitter with one small package per language (a few MB together), and Pygments for colours.

## The plan

Every step ends with something that works in the real window, with tests, a commit and a work log. Before each step its own short design is written.

### Part four: comfort

| Step | What you can do after it | Your point |
|---|---|---|
| 19 | use *Browse* in every question window | 5 |
| 20 | make a card taller for a bigger title, wider for a longer one; size the contents on their own | 1 |
| 21 | click a link to another canvas; open it in a new window with right-click | 7 |
| 22 | look at a canvas without arrows; ask one card for its relations | 8 |

### Part five: files

| Step | What you can do after it | Your point |
|---|---|---|
| 23 | see coloured code, Markdown, CSV tables, SVG, fonts, archives, and raw bytes for everything unknown | 2 |
| 24 | see PDF pages, a picture from a video, sound, office documents and SQLite tables | 2 |
| 25 | edit text files in plain text: cursor, selection, copy, paste, undo, search | 3 |
| 26 | switch the editor to coloured code; indenting and line numbers | 3, 4 |
| 27 | write rich notes on the card: headings, bold, lists, check boxes, links | 4 |

### Part six: the hidden hypergraph

| Step | What you can do after it | Your point |
|---|---|---|
| 28 | (inside) pieces, patches, and cards as hyperedges | 8 |
| 29 | open HTML, YAML and JSON as lists in lists: fold, choose any rows, copy just those with their indentation | 6 |
| 30 | change, add and move rows; edit HTML attributes with suggestions | 6 |
| 31 | do the same with Python, JavaScript and CSS, moving whole blocks as in Scratch | 6 |
| 32 | open HTML, CSS, JS and "only the text" of one page in four windows, with the browser following | 8 |
| 33 | go from a class in HTML to its CSS and JS; rename it everywhere at once | 8 |

### Part seven: whole projects

| Step | What you can do after it | Your point |
|---|---|---|
| 34 | see Python classes as UML that follows the code | 8 |
| 35 | change the code by changing the UML: names, methods, inheritance | 8 |
| 36 | have documents, tests and fixtures joined to the code they belong to | 8 |
| 37 | fly through the whole hypergraph in 3D | 8 |

## Hard parts

- **Recognising a piece after an edit.** Matched by place, kind, name and content. When two fit equally well, the program asks instead of guessing.
- **What the code does not say.** A class name built by JavaScript while it runs cannot be found by reading. Such places are marked as unsure, and a rename lists them.
- **The editor** will not have everything a grown code editor has. No plug-ins, no debugger.
- **Showing every file type** is not possible; whatever is unknown shows its bytes and properties.

## Open questions

1. Is a card as a hyperedge meant as in the table above?
2. Is decision 5 what "unless we delete things" means?
