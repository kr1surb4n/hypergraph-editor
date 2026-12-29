# hypergraph_library

Keeps what is joined with what: relations and groups of things. It knows no editor and needs no other package; only taking files apart needs tree-sitter.

Everything about a folder is in its `.canvas/hypergraph.json`, with one line for each relation, group and thing. A big library can be kept in `.canvas/hypergraph.db` instead, a database with the same records.

The easy way, with names instead of ids:

```python
from hypergraph_library import Hypergraph

graph = Hypergraph("my-project")
graph.join("app.py", "implements", "plan.md")
graph.join("Anna", "gives", "book", "Tom")     # any number of things
for relation in graph.find(about="Tom"):
    print(relation)                            # Anna — gives → book, Tom
```

It also has `take_out`, `forget`, `group`, `change` (all or nothing) and `watch`. From other languages the same goes through `hypergraph talk FOLDER`, one line of JSON at a time. In the project there are a tutorial, `docs/tutorials/build-your-own-application.md`, and the folder `examples`.

Underneath are the four doors, with ids:

```python
from hypergraph_library import Edge, Library, Thing

library = Library("my-project")
library.change(
    put=[Edge("r1", "relation", "implements", ("fs:app.py", "fs:plan.md"))],
    things=[Thing("fs:app.py", "file", "app.py"), Thing("fs:plan.md", "file", "plan.md")],
)
print(library.find(thing="fs:app.py", above=True)[0].sentence())  # app.py — implements → plan.md
```

| Door | What it does |
|---|---|
| `get(id)`, `edges()`, `things()` | gives one relation, group or thing, or all of them |
| `find(thing, label, above)` | gives relations as sentences, also from the folders above |
| `change(put, remove, things)` | does everything in one step, or nothing and raises `NotPossible` with the reason |
| `kinds(above)`, `change(kinds, drop_kinds)` | the kinds of relations: how all relations with one word look, the roles of their ends, a filter |
| `watch()` | `watch().changed()` says whether somebody wrote the file since the last question |

## As a command

| Command | What it does |
|---|---|
| `hypergraph get [FOLDER]` | says all relations and groups as lines |
| `hypergraph find [FOLDER] [--about THING] [--word WORD] [--above] [--words]` | says relations as lines, or with `--words` as sentences |
| `hypergraph watch …` | the same as `find`, and then every change |
| `hypergraph talk [FOLDER]` | talks with a program in any language: one line of JSON for a question, one for the answer |
| `hypergraph store database [FOLDER]`, `hypergraph store text [FOLDER]` | keeps the library in a database, or as readable text; the old file stays under another name |
| `hypergraph analyse [FOLDER] [--here]` | says in plain words how the code is connected and what stands out, for the folder and those below; the second needs `pip install hypernetx xgi` |
| `hypergraph pieces FILE` | lists the pieces of a file, each with its line |
| `hypergraph change [FOLDER]` | reads such lines and writes them down: what comes together in one step, or not at all |

A line is a record of HIF, or plain words with tabs between: `app.py⇥implements⇥plan.md`. With `"gone": true` a record takes something away;
`{"all": true}` says that this was everything. Pipes are only in `get`. What merely came through a plug (`copy`) is left out everywhere.
In the editor every script finds the command. Elsewhere it is `src/hypergraph_library/bin/hypergraph`.

| File | Job |
|---|---|
| `model.py` | the words: `Edge`, `Thing`, `Kind`, `Statement` |
| `rules.py` | no circles, no thing in two groups |
| `store.py` | reading, writing in one step, one program at a time |
| `library.py` | the four doors |
| `lines.py`, `changing.py` | says what is kept as lines, and takes lines in |
| `__main__.py`, `bin/hypergraph` | the four doors as commands |
| `texts.py` | reads text without losing anything, writes it in one step, remembers the smallest change |
| `pieces.py`, `languages.py` | takes a file apart: elements, rules, functions, pairs, paragraphs |
| `marks.py` | remembers a piece and finds it again after the file was edited |
| `choosing.py` | gives the words of only the chosen pieces, with indentation and commas |
| `blocks.py`, `code_words.py` | where rows of code may stand and what they need; suggestions for them |
| `arranging.py` | changes, adds, moves and takes out pieces; refuses what would break the file |
| `easy.py` | the library in everyday words: `Hypergraph` and `Relation` |
| `talking.py` | the same for every other language, over a pipe |
| `code_links.py` | which files of a project use which others: Python, C, C++, PHP, JavaScript |
| `space.py` | gives everything in a hypergraph a place in space |
| `database.py` | keeps a big library in an SQLite file, and reads only what is near |
| `whole.py` | brings the libraries of a folder and all below it together |
| `analysis.py` | says what HyperNetX and XGI find out, in sentences |
| `joined.py` | finds the tests, fixtures and documents that belong to Python code |
| `python_names.py` | finds every place of a class or a member in Python files, and renames it there only |
| `python_changes.py` | changes members, bases and classes with as little other text as possible |
| `python_classes.py` | reads the classes of Python files: members, what they extend and what they hold |
| `shared_names.py` | follows classes, ids, variables and links through HTML, CSS and JavaScript, and renames them everywhere |
| `gathered.py` | looks at pieces of many files at once, and puts changed words back |
| `html_words.py` | suggests names of elements, attributes and values |
| `patches.py` | changes parts of several files, all or none, and takes it back |

## Pieces of files

```python
from hypergraph_library.marks import find_again, mark_of
from hypergraph_library.patches import Patch, edit_of
from hypergraph_library.pieces import open_pieces

page, style = open_pieces("page.html"), open_pieces("page.css")
rule = next(one for one in style.all() if one.name == ".big")
edit = edit_of([style], [Patch(style.path, *rule.spans["name"], ".huge")])
edit.do()    # writes all files or none
edit.undo()  # the same back

mark = mark_of(style, rule)                          # what has to be remembered
find_again(open_pieces("page.css"), mark)  # [piece]; [] when gone, several when nobody can tell
```

The id of a file is `fs:` and its path in the folder. A damaged file raises `Damaged` and is never written over;
`keep_aside()` moves it out of the way. Fields and kinds that this version does not know stay in the file.
