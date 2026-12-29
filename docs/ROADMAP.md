# The road, step by step

Every single planned feature, with a mark for done or not: `FEATURES.md`.

Each step must work in the real window before the next one starts.

## Part one — the foundation

*You can arrange, inspect, link, look into and group everything in your folders. Files are never changed.*

| Step | What you can do after it | Design |
|---|---|---|
| 1. Core | (inside) ids, commands, rules, history | `design/foundation/step-01`, `step-02` |
| 2. Canvas | pan, zoom, select, move, resize, delete, **undo** | `step-05`, slice A |
| 3. Representations | show a card as name, preview, image, properties, note | `step-03`, slice B |
| 4. Safe saving | trust that nothing is lost | `step-06` |
| 5. Portals and moving around | enter a folder, come back, look inside in place | `step-04`, slice D |
| 6. Links | use a thing from another canvas; allow editing; make a real copy | `step-04`, slice C |
| 7. Groups | put cards together and fold them up | `step-04` 4.3a |

## Part two — meaning and power

| Step | What you can do after it | Decide first |
|---|---|---|
| 8. Named relations ✅ 2026-12-27 | say "this *implements* that", follow it, search it (two or more ends) | decided: yes, relations also show in the folders below |
| 9. File operations ✅ 2026-12-27 | really move, copy, link and delete files | decided 2026-12-25: every file is locked; you unlock the one card you want to work on |
| 10. Watching the disk ✅ 2026-12-27 | see new files without pressing reload | |

## Part three — the hypergraph

| Step | What you can do after it |
|---|---|
| 11. Graph view ✅ 2026-12-28 | press G and see the relations as a graph; relations about relations; HIF import and export; the most connected things |
| 12. Perspectives ✅ 2026-12-28 | press L or T and see the same canvas as a list or a table; one per window (rule 10 in `PROJECT.md`) |
| 13. Live cards ✅ 2026-12-28 | a script card that shows its latest output; groups that carry values (`${name}`) |
| 14. Materialize ✅ | turn a group into a real folder |
| 15. Several programs at once ✅ 2026-12-28 | work on one canvas in several windows, for example canvas and graph side by side |
| 16. Dogfooding | organise this project inside itself |
| 17. Open in a new window ✅ 2026-12-28 | right-click a folder, a portal or a group → *Open in new window*; dock the windows with your window manager |
| 18. More for scripts and values ✅ | type a command by hand on a card; send a line of text to a running program; use `${name}` in names and portal targets |

**About step 17** (asked for by the user on 2026-12-28)

- Wanted for sure: folders and groups. Portals: decided 2026-12-28, yes; it opens the folder the portal looks into.
- A **folder** is a canvas of its own, so this part needed nothing else and is built.
- A **group** lives on the same canvas as the window it came from. Two windows then change one canvas, which works since step 15.
- A window on a group shows only what is inside that group.

# The editor and the library

Approved by the user on 2026-12-28. Why and how: `design/2026-12-28-perspectives-of-a-project-design.md`. Stages B and C can change places.

## Stage A: comfort (editor)

| Step | What you can do after it |
|---|---|
| 19 ✅ 2026-12-28 | use *Browse* in every question window |
| 20 ✅ 2026-12-28 | size titles and contents separately |
| 21 ✅ 2026-12-28 | click a link to another canvas; open it in a new window with right-click |
| 22 ✅ 2026-12-28 | see Unix links and where they lead, follow them, make new ones |

## Stage B: programming by drawing (editor)

| Step | What you can do after it |
|---|---|
| 23 ✅ 2026-12-28 | connect two script or command cards with a pipe and run them together |
| 24 ✅ 2026-12-28 | put a filter on the arrow; split and merge; use notes as source and as screen |
| 25 ✅ 2026-12-28 | run a whole flow continuously, see what passes, stop it |
| 26 ✅ 2026-12-28 | show output as a number, a bar or a line over time: a system monitor on a canvas |
| 27 ✅ 2026-12-28 | plug a program into a group or canvas, so that its lines become cards and relations |

## Stage C: every file (editor)

| Step | What you can do after it |
|---|---|
| 28 ✅ 2026-12-28 | see coloured code, Markdown, CSV, SVG, fonts, archives, and bytes of everything unknown |
| 29 ✅ 2026-12-28 | see PDF, video pictures, sound, office documents, SQLite tables |
| 30 ✅ 2026-12-28 | edit text files: cursor, selection, copy, paste, undo, search |
| 31 ✅ 2026-12-28 | switch to coloured code, with line numbers and indenting |
| 32 ✅ 2026-12-28 | write rich notes directly on the card |

## Stage D: the library begins, and you define your own world (both parts)

| Step | What you can do after it |
|---|---|
| 33 ✅ 2026-12-28 | (inside) relations and groups live in the library; the editor looks and works as before |
| 34 ✅ 2026-12-28 | relate things on two canvases |
| 35 ✅ 2026-12-28 | define your own kinds of arrows: line, colour, arrowhead, roles, and a filter that comes with them |
| 36 ✅ 2026-12-28 | save your own views and open them on other folders |
| 37 ✅ 2026-12-28 | plug the library's answers into cards and canvases, and send changes back |

## Stage E: the hidden hypergraph of software (both parts)

| Step | What you can do after it |
|---|---|
| 38 ✅ 2026-12-28 | (inside) pieces of files and patches |
| 39 ✅ 2026-12-28 | open HTML, YAML and JSON as lists in lists; copy only the chosen rows, with indentation |
| 40 ✅ 2026-12-28 | change, add and move rows; HTML attributes with suggestions |
| 41 ✅ 2026-12-28 | do the same with Python, JavaScript and CSS, moving blocks as in Scratch |
| 42 ✅ 2026-12-28 | let any view show any pieces from any files; a change in one shows in all others and in a web browser. Tested with a small web page |
| 43 ✅ 2026-12-28 | follow connections between files, such as a class in HTML and its CSS; rename it everywhere at once |
| 44 ✅ 2026-12-28 | see Python classes as UML that follows the code |
| 45 ✅ 2026-12-28 | change the code by changing the UML |
| 46 ✅ 2026-12-28 | have documents, tests and fixtures joined to their code |

## Stage F: hypergraphs for everybody (library)

| Step | What you can do after it |
|---|---|
| 47 ✅ 2026-12-28 | analyse your hypergraph with HyperNetX and XGI, in plain words |
| 48 ✅ 2026-12-28 | keep big hypergraphs in a database, SQLite first |
| 49 ✅ 2026-12-28 | fly through the whole hypergraph in 3D |
| 50 ✅ 2026-12-28 | build your own application: a small Python library with examples and a tutorial, and the four doors open to other languages |

## Stage G: what was missing in daily use

Asked for by the user on 2026-12-29, after using the program. The order is by how often it gets in the way.

| Step | What you can do after it |
|---|---|
| 51 ✅ 2026-12-29 | make a new text file or folder on the canvas, and turn a note into a text file |
| 52 ✅ 2026-12-29 | see and analyse how the files of a project are connected, in Python, C, C++, PHP and JavaScript |
| 53 ✅ 2026-12-29 | scroll the text inside a card, down and to the right, without changing its shape; on or off for each card |
| 54 ✅ 2026-12-29 | see the type of every file, in words and colour, and choose the colour of a note or any card |
| 55 ✅ 2026-12-29 | see C, C++, Java, Rust, bash and XML as nested lists, and change them like HTML |
| 56 ✅ 2026-12-29 | see the structure of C, C++, Java and Rust programs as UML |
| 57 ✅ 2026-12-29 | open a file with the program your system uses for it, or another one, and see the system's icons |
| 58 ✅ 2026-12-29 | see an HTML page rendered inside its card |
| 59 ✅ 2026-12-29 | play video and sound, with controls |
| 60 ✅ 2026-12-29 | open an SQLite file and scroll through all its rows and columns |
| 61 ✅ 2026-12-29 | add your own looks to cards: a command that gets the name, path and contents, and whose answer is shown |
| 62 ✅ 2026-12-29 | draw as in Excalidraw: shapes, lines, pen, text, styles, lining up, copy and paste |
| 63 ✅ 2026-12-29 | open a demo project that shows every feature, each in its own folder, with real source code to take apart (Django, bash, and small C++, Java and Rust programs) and the `hypergraph` command |

## How every step is done

1. Write what a person should be able to do, in one sentence.
2. Write a test that fails because they cannot.
3. Put the logic in a module that knows nothing about the window. Make the test pass.
4. Connect it to the window. Add a test that uses the real mouse and keyboard.
5. Look at a picture of the result.
6. Run `./tasks.sh test`. Commit. Update `PROJECT_STATE.md` and `NEXT_STEPS.md`.
