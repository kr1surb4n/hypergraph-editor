# The editor and the hypergraph library: design and plan

*Proposal, second version, 2026-12-28. Waiting for the user's approval. Nothing of it is built. The first version is commit 568f033.*

The goals are in `docs/PROJECT.md`, "The two parts of the project". This says how to get there.

## What changed since the first version

| First version | Now |
|---|---|
| One program | An editor and a library; the library knows nothing of the editor |
| The canvas loses all its arrows | Arrows you draw stay. Connections the program finds in files stay hidden |
| 3D replaces the graph on G | The graph on G stays for relations you made; 3D is one more view, for the whole hypergraph |
| Relations are words | You define your own kinds of relation: look, roles, functions |
| Fixed perspectives | You make and save your own views |
| Relations join things on one canvas | They also join things on two canvases |
| Unix links are skipped | They are shown, followed and made |

## Who does what

| | Editor (first part) | Library (second part) |
|---|---|---|
| Holds | places, sizes, looks, views, open windows | things, relations, groups, pieces of files |
| Does | draws, takes mouse and keys, asks before danger | finds, connects, checks and makes changes, stores |
| Saves | `.canvas/`, places and looks | `.canvas/`, relations and groups as readable text; later databases |
| Code | `workspace_core`, `workspace_shell_dpg` | a new package; a test makes sure that it never imports the editor |

The editor uses only four doors of the library: **get**, **find**, **change**, **watch**. Other applications get the same four.

## Words

| Word | Meaning |
|---|---|
| **Thing** | Anything that can be joined: a file, a folder, a note, a canvas, a piece, a relation. Known by where it lives and its id there. |
| **Piece** | The smallest editable part of a file: an HTML element, a CSS rule, a function, a paragraph. It knows its exact place. |
| **Hyperedge** | Joins any number of things. A file joins its pieces, a group its members, a relation its ends. |
| **Card** | How the editor shows one thing. The same thing can have many cards and many looks. |
| **Kind of relation** | Defined by you: its word, line, colour, arrowhead, the roles of its ends, and the functions attached to it. |
| **View** | Which things, in which form (canvas, list, nested list, table, diagram, graph), with which looks. Has a name and is saved. |
| **Patch** | The smallest change of text that does what you asked. One edit can hold patches for several files and is undone as one. |

## Relations between two canvases

**Today:** not directly. You first bring the thing here with *Use on this canvas* and relate the link. Inside, the program already knows every thing by its folder and id, so the step to real ones is small.

**Then:**

1. Click a card, press R, choose *With something on another canvas*.
2. Go there: another window, a link or a portal. Click the other thing and type the word.
3. Each canvas shows the half it has: the arrow ends in a small tag, `→ implements · design/plan.md`. A click on the tag goes there.

It is saved once, in the nearest folder that both canvases lie in. Both already read the folders above them, so both find it. Saving it on both sides was rejected, because the copies would drift apart. When the two canvases share no folder you can write in, it is saved in your home folder.

## Functions on relations

A function is a script or a command that you attach to a kind of relation. It gets the ends of the relation and can answer with words to show on the arrow, or with changes to make. Changes go through the same checks and undo as yours. Examples: "do the tests pass?" on `tests`, "is the copy older than the original?" on `derived from`.

## Your own views

1. **Without code:** arrange a window the way you like, choose *Save as view*, give it a name. The view can be opened on any folder it fits.
2. **With choices:** which kinds of things, which relations to follow, what each row or card says, colours, letter sizes.
3. **With code:** a Python file in a folder of plug-ins adds a new form or look.

## Approaches

| | Good | Bad |
|---|---|---|
| **A. Files are the truth; the library reads pieces and keeps only what files cannot say (chosen)** | Git and every other program keep working | a piece must be recognised again after an edit |
| B. A hypergraph database is the truth; files are written from it | simple inside | loses spacing and comments; ties everybody to one database |
| C. Use one of today's libraries as the inside of ours | much is ready | they are made for analysis, not for editing, undo and text in files |

Today's libraries are still the start: HyperNetX and XGI are connected for analysis, and HIF, the format they share, is already read and written here.

**When to split off the library:** after the editor's comforts, before relations grow. Earlier delays what annoys today; later means building relations twice.

## Tried out

- **Browse:** the question window takes every click, also those meant for the file browser. As a normal window it does not.
- **Typing:** a hidden text field catches typed letters correctly, `zażółć {x}` included. So the editor can be drawn by this program, which colours and rich text need.
- **Pieces:** tree-sitter gives exact places in HTML, CSS, JavaScript, Python and YAML, also in broken HTML. 650 KB of Python took 0.06 seconds.

Not tried yet: HyperNetX, XGI, any database, 3D.

## Decisions in this proposal

1. **Sizes.** The title's letters grow with the card's height; the width only decides where it is cut with `…`. Contents keep their own letter size, changed with Ctrl+wheel over a chosen card.
2. **Links to canvases** are small cards. Click follows, dragging moves, right-click offers *Open in new window*. Folders and portals keep the double-click.
3. **Unix links** show where they lead. Removing one never touches what it leads to. Circles are stopped.
4. **Saving.** Ctrl+S in the text editor; Enter in lists, properties and diagrams. Ctrl+Z takes back both.
5. **Locks.** Editing text needs no unlocking. Deleting, moving and renaming real files stay locked.
6. **The browser** is your own. The folder is served to this computer only, after you choose *Open in browser*.
7. **Rich notes** are saved as Markdown.
8. **UML begins with Python class diagrams.**
9. **Old canvases keep opening.** When relations move to the library, the old save file is kept beside the new one.
10. **New libraries:** tree-sitter and Pygments. HyperNetX and XGI only if you want analysis; the editor runs without them.

## The plan

Every step ends with something that works, with tests, a commit and a work log, and starts with its own short design.

### Stage A: the editor becomes comfortable (first part)

| Step | What you can do after it |
|---|---|
| 19 | use *Browse* in every question window |
| 20 | size titles and contents separately |
| 21 | click a link to another canvas; open it in a new window with right-click |
| 22 | see Unix links and where they lead, follow them, make new ones |

### Stage B: the editor works with every file (first part)

| Step | What you can do after it |
|---|---|
| 23 | see coloured code, Markdown, CSV, SVG, fonts, archives, and bytes of everything unknown |
| 24 | see PDF, video pictures, sound, office documents, SQLite tables |
| 25 | edit text files: cursor, selection, copy, paste, undo, search |
| 26 | switch to coloured code, with line numbers and indenting |
| 27 | write rich notes directly on the card |

### Stage C: the library begins, and you define your own world (both parts)

| Step | What you can do after it |
|---|---|
| 28 | (inside) relations and groups live in the library; the editor looks and works as before |
| 29 | relate things on two canvases |
| 30 | define your own kinds of relation: line, colour, arrowhead, roles |
| 31 | attach functions to them |
| 32 | save your own views and open them on other folders |

### Stage D: the hidden hypergraph of software (both parts)

| Step | What you can do after it |
|---|---|
| 33 | (inside) pieces of files and patches |
| 34 | open HTML, YAML and JSON as lists in lists; copy only the chosen rows, with indentation |
| 35 | change, add and move rows; HTML attributes with suggestions |
| 36 | do the same with Python, JavaScript and CSS, moving blocks as in Scratch |
| 37 | open HTML, CSS, JS and "only the text" of a page in four windows, with the browser following |
| 38 | go from a class in HTML to its CSS and JS; rename it everywhere at once |
| 39 | see Python classes as UML that follows the code |
| 40 | change the code by changing the UML |
| 41 | have documents, tests and fixtures joined to their code |

### Stage E: hypergraphs for everybody (second part)

| Step | What you can do after it |
|---|---|
| 42 | analyse your hypergraph with HyperNetX and XGI, in plain words |
| 43 | keep big hypergraphs in a database, SQLite first |
| 44 | fly through the whole hypergraph in 3D |
| 45 | build your own application: a small Python library with examples and a tutorial, and the four doors open to other languages |

## Hard parts

- **Recognising a piece after an edit.** Matched by place, kind, name and content. When two fit equally well, the program asks.
- **What the code does not say.** A class name built while JavaScript runs cannot be found by reading. Such places are marked as unsure.
- **The universal interface** is a goal, not yet a design. Step 45 is the first version of it; what it needs will be known better after stage D.
- **Databases.** SQLite is the safe start. Which hypergraph database comes after it is decided in step 43, by trying them.
- **Everything about the operating system** beyond files (programs, devices, settings) is not in these steps. Script and command cards already show such data.

## Open questions

1. When you delete a box in a diagram, does it vanish only from that view, with *Delete from the project…* as a separate action that asks first? Suggested: yes.
2. Does a function on a relation run only when you choose *Run*, or also by itself when an end changes, after you allowed it in that window? Suggested: the second.
