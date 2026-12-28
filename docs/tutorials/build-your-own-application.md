# Build your own application

In ten minutes you build a to-do list whose tasks wait for each other. You need Python, and nothing else.

## 1. Get the library

In the folder of this project:

```sh
./tasks.sh library
pip install dist/hypergraph_library-0.1.0-py3-none-any.whl
```

The library comes alone, without the editor, and needs no other package.

## 2. Join two things

Make a new folder and in it the file `first.py`:

```python
from hypergraph_library import Hypergraph

graph = Hypergraph(".")
print(graph.join("Paint the wall", "waits for", "Buy paint"))
```

Run it with `python first.py`:

```text
Paint the wall — waits for → Buy paint
```

That is a relation: a thing, a word, and another thing. It is saved already, in the folder `.canvas`. Run it again, and nothing changes, because the same sentence is kept only once.

## 3. Join more than two

This is what makes a hypergraph: one relation can join as many things as you like.

```python
from hypergraph_library import Hypergraph

graph = Hypergraph(".")
graph.join("Paint the wall", "waits for", "Move the shelf")
graph.join("Anna", "lends", "ladder", "Tom")
for relation in graph.find(about="Tom"):
    print(relation.names)
```

```text
('Anna', 'ladder', 'Tom')
```

## 4. Ask

```python
from hypergraph_library import Hypergraph

graph = Hypergraph(".")
for relation in graph.find(about="Paint the wall", word="waits for"):
    print(relation.names[1])
```

```text
Buy paint
Move the shelf
```

## 5. Look at it

Open the folder in the editor: `./tasks.sh run your-folder`. Right-click the canvas and choose *Show what programs wrote here*. Press `3` to fly through it.

Leave the window open and run your program again with other words. The window shows them by itself.

## 6. The whole program

It is in [examples/todo.py](../../examples/todo.py), and it is about fifty lines long.

```sh
python todo.py add "Paint the wall" "Buy paint" "Move the shelf"
python todo.py done "Buy paint"
```

## All words

| Python | What it does |
|---|---|
| `Hypergraph(folder)` | opens a folder |
| `join(first, word, *others)` | joins things, and gives the relation |
| `find(about=…, word=…)` | gives relations: `.names`, `.word`, `.id` |
| `take_out(relation)`, `forget(thing)` | takes a relation out, or a thing out of all relations |
| `group(name, things)`, `groups()` | puts things together under a name |
| `change(join=[…], take_out=[…])` | several at once: all or nothing |
| `watch()` | gives what came and what went, as it happens |

Good to know:

- What nothing joins is not kept. A task alone needs a relation such as `join(task, "is a", "task")`.
- The name of a file in the folder means this file, so your relations appear on its card.
- A relation can be joined like a thing: `join("Tom", "knows that", relation)`.
- What cannot be done raises `NotPossible`, and its text says why.

## In other languages

Start `hypergraph talk FOLDER` from your program. Write one line of JSON for each question, and read one line for each answer:

```json
{"id": 1, "do": "join", "things": ["Paint the wall", "Buy paint"], "word": "waits for"}
{"id": 2, "do": "find", "about": "Buy paint"}
{"id": 3, "do": "watch"}
```

| `do` | What else it says |
|---|---|
| `join` | `things`, the first one is the subject; `word` |
| `find` | `about`, `word`, or nothing |
| `get`, `take_out` | `relation`: its id |
| `things`, `groups` | |
| `group` | `name`, `things` |
| `forget` | `thing` |
| `change` | `join`: lists such as `["Anna", "lends", "ladder", "Tom"]`; `take_out`: ids |
| `watch` | |

- An answer has the `id` of its question, and `answer` or `problem`.
- A relation is `{"id", "word", "names", "ends", "sentence"}`.
- After `watch`, lines such as `{"came": […], "went": […]}` arrive between the answers.

[examples/hypergraph.mjs](../../examples/hypergraph.mjs) does this for JavaScript, and [examples/cookbook.mjs](../../examples/cookbook.mjs) uses it. A shell script can write such a line too, and gets sentences with `hypergraph find`: see [examples/who_waits.sh](../../examples/who_waits.sh).
