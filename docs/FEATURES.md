# Every planned feature, and whether it exists

*Checked against the code on 2026-12-28. Gathered from the design documents of both attempts.*

| Mark | Meaning |
|---|---|
| ✅ | works now, in the second version |
| 🟡 | partly: the note says what is missing |
| ⬜ | planned, not built |
| ✖ | left out on purpose |

**First version** says what the archived program had: **yes** = in its window, **code** = only in its library, with no button, **–** = no.

## 1. Canvas

| | Feature | First version | Note |
|---|---|---|---|
| ✅ | Open any folder as a canvas (argument, `PROJECT_FOLDER`, `.env`, current folder) | yes | |
| ✅ | Drag cards; the place is remembered | yes | |
| ✅ | Zoom around the pointer, move the view, fit everything | – | the first one could only scroll |
| ✅ | Resize any card | – | the first one could resize boxes only |
| ✅ | Select several cards with Ctrl+click | yes | |
| ✅ | Select several cards by drawing a rectangle | yes | Shift+drag |
| ✅ | Find a card by its name, or a note by its words | – | Ctrl+F; added 2026-12-27, not in the old plans |
| ✅ | Open another folder from the window | – | Ctrl+O, by typing or with a file browser; added 2026-12-27, not in the old plans |
| ✅ | Undo and redo | – | |
| ✅ | Hide cards and show them again | code | |
| ✅ | Levels: move a card up or down the pile | – | |
| ✅ | Titles follow the height of the card; letters of the contents are sized with Ctrl + and Ctrl − | – | changed by the user on 2026-12-28; before, all text grew with its box |
| ✅ | Colour per kind of card | yes | |
| ✅ | A demo project with every feature and real source code | – | `./tasks.sh demo` |
| ✅ | Drawing: shapes, lines, arrows, pen, text, eraser, colours, fills, by hand | D | *Draw* |
| ✅ | Line up cards, or give them the same distance | – | *Line up …* with several chosen |
| ✅ | Copy, cut, paste and double cards that are not real files | Ctrl+C, X, V, D | – |
| ✅ | Looks of your own: a command makes what a card shows | – | *Represent as…* → *New look…* |
| ✅ | Every row and column of an SQLite table, however long | PgDn | *Scroll its contents* |
| ✅ | Films and sounds play in their cards, with place and loudness | Space | double-click, or the button on the card |
| ✅ | An HTML file shown as a finished page inside its card | – | *Represent as…* → *As a page* |
| ✅ | Open a file or folder with a program of the system; system icons on cards | – | right-click, *Open with …* |
| ✅ | C, C++, Java and Rust programs as UML diagrams that follow the code | – | right-click, *Show classes as UML* |
| ✅ | C, C++, Java, Rust, bash and XML as nested lists that can be changed | – | right-click, *Open as nested list* |
| ✅ | Choose the colour of one card or several | – | right-click, *Colour* |
| ✅ | See the type of every file, in words and colour | – | on the card, in the list and the table |

## 2. Files and folders

| | Feature | First version | Note |
|---|---|---|---|
| ✅ | A card for every file and folder | yes | |
| 🟡 | Dotfiles hidden, with a switch to show them | code | hidden, but there is no switch |
| ⬜ | Show symbolic links as links | – | they are skipped |
| ✅ | A renamed file keeps its place | yes | |
| ✅ | A deleted file's place is kept for its return | yes | |
| ✅ | Notice new, vanished, renamed and edited files without F5 | – | within about a second |
| ✅ | Move, copy, rename and delete real files | – | locked until unlocked on that card; delete means the trash; one at a time, folders are not copied yet |
| ⬜ | Drag a file card to move, copy or link the file | – | step 9 |
| ✅ | Make a new real file or folder; turn a note into a text file | – | right-click the canvas or the note |

## 3. Ways to show a card

| | Feature | First version | Note |
|---|---|---|---|
| ✅ | Name, text preview, picture, properties, raw properties, plain card | – | the first one showed names only |
| ✅ | Preview of coloured code, Markdown, CSV, SVG, fonts, archives; bytes of any file | – | the beginning only |
| ✅ | Preview of PDF, video, sound, office documents, SQLite; turning their pages | – | not the old doc, xls, ppt; no playing |
| ✅ | Scroll text, code, tables, databases and notes inside a card | – | right-click, *Scroll its contents*; wheel, Shift + wheel, or the bars |
| ✅ | Choose the look per card with a right-click | – | |
| 🟡 | Add a new look without changing the core | – | works in code; no plug-in folder, no settings per look |
| ✅ | Edit text files: select, copy, paste, undo, search; unsaved words survive a crash | – | up to 5 MB |
| ✅ | See HTML, YAML and JSON as nested lists that fold; copy only the chosen rows, with indentation | – | |
| ✅ | Change, add, move and take out rows of HTML, YAML and JSON; HTML names, attributes and values are suggested | – | |
| ✅ | See what your own applications write: as notes with their relations | Right-click the canvas, *Show what programs wrote here*; see [the tutorial](tutorials/build-your-own-application.md) | |
| ✅ | Fly through the whole hypergraph in 3D: turn, fly, find, choose, go to the canvas of a thing | Button *3D* or key `3`; also in a new window | |
| ✅ | Keep a big library in a database (SQLite) and go back to text | From 2000 relations on: right-click the canvas, *Keep the relations in a database*; or `hypergraph store` | |
| ✅ | Say in plain words what stands out among the relations: parts, what holds them together, close groups, repetitions | Right-click the canvas, *Analyse the relations…* | |
| ✅ | The tests, fixtures and documents of a Python file or class beside it, with arrows that follow the words | Right-click, *Show its tests and documents* | |
| ✅ | Change Python code through its UML diagram: members, names everywhere, bases, new and deleted classes | Double-click a line, or right-click a class | |
| ✅ | Python classes as a UML diagram that follows the code | Right-click a Python file or folder | |
| ✅ | Follow a class, id or variable through HTML, CSS and scripts, and rename it everywhere | F12, F2 | |
| ✅ | One card with pieces of several files; a change shows everywhere | – | |
| ✅ | A page in the web browser that follows changes | – | only for this computer |
| ✅ | Python, JavaScript and CSS as blocks that are moved as in Scratch, with suggestions | – | also inside a page |
| ✅ | Edit code in colour, with line numbers and help with indenting | – | colours up to 1 MB |
| ⬜ | Edit file properties and picture data (EXIF) | – | |
| ⬜ | Show raw bytes (hex) | – | |
| ✅ | Live card: a script that shows its latest output | – | once, or every so many seconds |
| ✅ | Run, answer and stop programs from a card | right-click → Run | scripts, and commands typed on a card; no full terminal |

## 4. Notes

| | Feature | First version | Note |
|---|---|---|---|
| ✅ | Notes that live on the canvas, not as files | yes | |
| ✅ | Edit a note directly on its card | yes | in the list and the table in a small window |
| ✅ | Rich notes: headings, bold, italic, lists, boxes to tick, quotes, links, code | – | saved as Markdown; no tables or pictures |

## 5. Groups and boxes

| | Feature | First version | Note |
|---|---|---|---|
| ✅ | Group cards, name, fold, open, ungroup | yes | giving a name is new |
| ✅ | Groups inside groups | code | |
| ✅ | Take one card out of a group, or add one to it | yes | |
| ✖ | Members cannot leave the box when dragged | yes | the frame grows around them instead |
| 🟡 | A group with a canvas of its own that you can enter | – | you can enter it; its cards still lie on the folder's canvas |
| ✅ | A group that carries values (`${name}`) for what is inside | – | in notes, scripts, commands, names and portal targets |
| ⬜ | A group with inputs and outputs | – | |
| ✅ | Turn a group into a real folder | right-click a frame → Turn into a folder… | only unlocked files; notes become text files; Ctrl+Z |

## 6. Portals, moving around, links

| | Feature | First version | Note |
|---|---|---|---|
| ✅ | Enter a folder and come back along the trail | 🟡 | tabs instead of a trail |
| ✅ | Look into another folder on this canvas (portal), also nested; loops are stopped | 🟡 | a floating window instead |
| ✅ | Pipes: an arrow `\|` sends what one script or command says to the next; they run and stop together | – | with filters on the arrow (`\| grep error`), notes and files as source, notes as screen |
| ✅ | See on the arrows what passes; repeat a whole flow; stop everything at once | – | running again when a file changes is not there yet |
| ✅ | Lines of a program become cards and relations in a group or behind a portal | – | HIF records, tabs, or plain names; changes are not sent back yet |
| ✅ | Output as a big number, bars or a line over time; ready-made monitors | – | one line per card; monitors read Linux files |
| ✅ | Unix links: see where they lead, follow them, make new ones | – | they are not corrected when the file they lead to is renamed |
| ✅ | Links to other canvases: click to follow, right-click for a new window | – | asked for on 2026-12-28 |
| ⬜ | Several folders open in tabs | yes | wanted (2026-12-28); a window still shows one at a time |
| ✅ | Open a folder, a portal or a group in a new window | – | |
| ✅ | Use a note, file or folder from another canvas here (link) | – | |
| ⬜ | Link a portal or a group | – | |
| ✅ | Links are read-only until you allow editing | – | |
| 🟡 | Edit the original through a link | – | notes only, not files |
| ✅ | Make a real copy | – | notes and text files |
| ✅ | A broken link stays, marked, and heals when the original returns | – | |
| ⬜ | A link follows an original that was renamed | – | |
| ⬜ | Move things on the other canvas through the portal | – | |
| ⬜ | Drag something out of a portal with a key held | – | today: right-click, *Use on this canvas* |

## 7. Relations: the hypergraph itself

| | Feature | First version | Note |
|---|---|---|---|
| ✅ | Named relation between two things ("this *implements* that") | code | |
| ✅ | One relation between three or more things | code | |
| ✅ | Follow and search relations | – | |
| ✅ | Relations drawn as arrows and junctions | – | on the canvas |
| ✅ | The relations as a graph that arranges itself | – | G |
| ✅ | A relation that points at another relation | – | |
| ✅ | Relations from parent folders also show below | code | paler, changed only where written |
| ✅ | The relations of another folder on your canvas, live; what you change goes back | folder, portal | – |
| ✅ | List the pieces of a file: `hypergraph pieces FILE` (HTML, CSS, JavaScript, Python, JSON, YAML, Markdown) | in scripts and commands | – |
| ✅ | The hypergraph library as a command: get, find, watch, change | in scripts and commands | – |
| ✅ | Your own views: form, kinds, names, relations, columns, colours; for any folder | – | V |
| ✅ | Your own kinds of arrows: line, head, colour, roles, a filter | – | a kind belongs to its word |
| ✅ | Relations between things on two canvases, also from window to window | – | each canvas shows its half as a tag; no pipes yet |
| ✅ | Exchange with other hypergraph programs (HIF) | – | edges with one node are left out |
| ✅ | How the files of a project are connected: Python, C, C++, PHP, JavaScript; as arrows and in plain words | – | right-click the canvas; whole files, not single functions |
| 🟡 | Calculations, such as "what is most connected" | – | only that one so far |

## 8. Several views

| | Feature | First version | Note |
|---|---|---|---|
| 🟡 | The same canvas as list, table or text | – | L and T; as text is missing |
| ✅ | Several windows on one canvas; a change in one shows in all | – | |
| ✖ | Saved arrangements of views | – | dropped by the user on 2026-12-28 |

## 9. Saving

| | Feature | First version | Note |
|---|---|---|---|
| ✅ | Saves by itself, as readable text inside the folder | yes | |
| ✅ | Looking around writes nothing | yes | |
| ✅ | Damaged save files are kept, never overwritten | – | |
| ✅ | A copied or moved folder keeps its canvas | yes | |
| ✅ | Two programs edit one canvas and the changes are merged | code | |
| ✖ | Undo history survives closing the program | – | |

## 10. The dream

| | Feature | First version | Note |
|---|---|---|---|
| 🟡 | Build this program inside itself | – | the project opens in itself; not yet used that way (step 16) |

## Not planned at all

Accounts, cloud, many users at once, games and themes.
