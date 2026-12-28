# The editor and the hypergraph library: design and plan

*Third version, approved by the user on 2026-12-28. What is built already: `docs/ROADMAP.md`. Earlier versions: commits 568f033 and 5c6a488.*

The goals are in `docs/PROJECT.md`, "The two parts of the project". This says how to get there.

## What changed since the second version

| Second version | Now |
|---|---|
| "Four windows on one web page" was a step | It was only an example. The step builds what makes such arrangements possible; the web page is how it is tested |
| Functions attached to relations | Pipes: arrows carry text from card to card, and a command on the arrow is a filter |
| The editor calls the library | Also the other way: the library's output can be plugged into cards and canvases |
| Deleting a box in a diagram was open | Decided by the user: it vanishes from that view only |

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
| **Kind of relation** | Defined by you: its word, line, colour, arrowhead, the roles of its ends, and a filter that can come with it. |
| **View** | Which things, in which form (canvas, list, nested list, table, diagram, graph), with which looks. Has a name and is saved. |
| **Patch** | The smallest change of text that does what you asked. One edit can hold patches for several files and is undone as one. |

## Relations between two canvases

**Today:** not directly. You first bring the thing here with *Use on this canvas* and relate the link. Inside, the program already knows every thing by its folder and id, so the step to real ones is small.

**Then:**

1. Click a card, press R, choose *With something on another canvas*.
2. Go there: another window, a link or a portal. Click the other thing and type the word.
3. Each canvas shows the half it has: the arrow ends in a small tag, `→ implements · design/plan.md`. A click on the tag goes there.

It is saved once, in the nearest folder that both canvases lie in. Both already read the folders above them, so both find it. Saving it on both sides was rejected, because the copies would drift apart. When the two canvases share no folder you can write in, it is saved in your home folder.

## Pipes: programming by drawing

The same as `A | filter | B` in a shell, drawn:

```
┌──────────┐    | grep error    ┌──────────┐
│ log.sh   │ ─────────────────▶ │ sort     │
└──────────┘                    └──────────┘
  standard output                standard input
```

- **No handles.** The tail of the arrow is standard output, the tip is standard input.
- **Drawing one:** relate two cards as today (R) and type `|` instead of a word. `| grep error` puts a filter on the arrow. Every other word stays an ordinary relation and sends nothing.
- **What can be connected:**

| | At the tail | At the tip |
|---|---|---|
| Script or command | what it says | what it reads |
| Note | its words | shows what arrives; its own words stay |
| Text file | its contents | no: use a command such as `tee file` |
| Group or canvas | later, see below | what arrives becomes cards |

- **Several arrows:** from one card, each gets a copy of everything. Into one card, the lines are mixed as they come.
- **Running:** *Run* on any card starts everything connected to it. Once, every so many seconds, or without end when a program does not end (`tail -f`). *Stop* ends all of it.
- **Nothing starts by itself** when a canvas is opened, also not a continuous one.
- **Errors** stay on the card that made them and are not sent on.
- **A slow reader makes the writer wait**, and a writer whose readers are all gone ends, as in Unix.
- **Circles** are refused, with the names of the cards in them.
- It stays within one canvas.

**To watch a system**, the output of a card can also be shown as a big number, a bar or a line over time.

## Plugging the library into cards and canvases

The library's four doors are also commands, so everything above works with it too: a card runs the library's `find` or `watch`, and an arrow carries the answer on.

A **group or a canvas** at the tip of an arrow understands lines that describe things and relations, one per line, in the words of HIF (node, edge, incidence):

1. A thing that arrives gets a card. One that changes changes its card. One that goes away is marked, and goes when you say so.
2. Places, sizes and looks are yours. They are kept by the thing's id when new lines arrive.
3. What you change on such cards comes out at the other side of the group as lines. Connect that to the library's `change` and the way is closed. Without such an arrow the cards are read-only.

Any script can write these lines, so this is built and tested **before** the library exists. The library is then one more source that fits the same plug.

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
- **Pipes:** splitting, merging and a filter on the arrow gave the right counts. An endless source ended with its reader. A slow reader held back a fast writer; 12 MB of memory.
- **Pieces:** tree-sitter gives exact places in HTML, CSS, JavaScript, Python and YAML, also in broken HTML. 650 KB of Python took 0.06 seconds.

Not tried yet: HyperNetX, XGI, any database, 3D.

## Decisions in this proposal

1. **Sizes.** The title's letters grow with the card's height; the width only decides where it is cut with `…`. Contents keep their own letter size, changed with Ctrl + and Ctrl − on whatever is selected, or from the menu (the user's idea, 2026-12-28).
2. **Links to canvases** are small cards. Click follows, dragging moves, right-click offers *Open in new window*. Folders and portals keep the double-click.
3. **Unix links** show where they lead. Removing one never touches what it leads to. Circles are stopped.
4. **Saving.** Ctrl+S in the text editor; Enter in lists, properties and diagrams. Ctrl+Z takes back both.
5. **Locks.** Editing text needs no unlocking. Deleting, moving and renaming real files stay locked.
6. **The browser** is your own. The folder is served to this computer only, after you choose *Open in browser*.
7. **Rich notes** are saved as Markdown.
8. **UML begins with Python class diagrams.** Deleting a box takes it out of that view only; *Delete from the project…* is a separate action that lists what it changes and asks (the first half decided by the user, 2026-12-28).
9. **Old canvases keep opening.** When relations move to the library, the old save file is kept beside the new one.
10. **New libraries:** tree-sitter and Pygments. HyperNetX and XGI only if you want analysis; the editor runs without them.

## The plan

Every step ends with something that works, with tests, a commit and a work log, and starts with its own short design.

### Stage A: comfort (editor)

| Step | What you can do after it |
|---|---|
| 19 | use *Browse* in every question window |
| 20 | size titles and contents separately |
| 21 | click a link to another canvas; open it in a new window with right-click |
| 22 | see Unix links and where they lead, follow them, make new ones |

### Stage B: programming by drawing (editor)

| Step | What you can do after it |
|---|---|
| 23 | connect two script or command cards with a pipe and run them together |
| 24 | put a filter on the arrow; split and merge; use notes as source and as screen |
| 25 | run a whole flow continuously, see what passes, stop it |
| 26 | show output as a number, a bar or a line over time: a system monitor on a canvas |
| 27 | plug a program into a group or canvas, so that its lines become cards and relations |

### Stage C: every file (editor)

| Step | What you can do after it |
|---|---|
| 28 | see coloured code, Markdown, CSV, SVG, fonts, archives, and bytes of everything unknown |
| 29 | see PDF, video pictures, sound, office documents, SQLite tables |
| 30 | edit text files: cursor, selection, copy, paste, undo, search |
| 31 | switch to coloured code, with line numbers and indenting |
| 32 | write rich notes directly on the card |

### Stage D: the library begins, and you define your own world (both parts)

| Step | What you can do after it |
|---|---|
| 33 | (inside) relations and groups live in the library; the editor looks and works as before |
| 34 | relate things on two canvases |
| 35 | define your own kinds of arrows: line, colour, arrowhead, roles, and a filter that comes with them |
| 36 | save your own views and open them on other folders |
| 37 | plug the library's answers into cards and canvases, and send changes back |

### Stage E: the hidden hypergraph of software (both parts)

| Step | What you can do after it |
|---|---|
| 38 | (inside) pieces of files and patches |
| 39 | open HTML, YAML and JSON as lists in lists; copy only the chosen rows, with indentation |
| 40 | change, add and move rows; HTML attributes with suggestions |
| 41 | do the same with Python, JavaScript and CSS, moving blocks as in Scratch |
| 42 | let any view show any pieces from any files; a change in one shows in all others and in a web browser. Tested with a small web page |
| 43 | follow connections between files, such as a class in HTML and its CSS; rename it everywhere at once |
| 44 | see Python classes as UML that follows the code |
| 45 | change the code by changing the UML |
| 46 | have documents, tests and fixtures joined to their code |

### Stage F: hypergraphs for everybody (library)

| Step | What you can do after it |
|---|---|
| 47 | analyse your hypergraph with HyperNetX and XGI, in plain words |
| 48 | keep big hypergraphs in a database, SQLite first |
| 49 | fly through the whole hypergraph in 3D |
| 50 | build your own application: a small Python library with examples and a tutorial, and the four doors open to other languages |

**Why pipes come before files:** scripts, commands and arrows already exist, so little is missing, and step 27 is the plug the library will need. Stages B and C do not depend on each other and can change places.

## Hard parts

- **Recognising a piece after an edit.** Matched by place, kind, name and content. When two fit equally well, the program asks.
- **What the code does not say.** A class name built while JavaScript runs cannot be found by reading. Such places are marked as unsure.
- **The universal interface** is a goal, not yet a design. Step 50 is the first version of it; what it needs will be known better after stage E.
- **Databases.** SQLite is the safe start. Which hypergraph database comes after it is decided in step 48, by trying them.
- **Everything about the operating system** beyond files (programs, devices, settings) is not in these steps. Steps 23 to 26 let you build your own for that.
