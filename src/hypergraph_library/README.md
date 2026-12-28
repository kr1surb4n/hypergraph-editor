# hypergraph_library

Keeps what is joined with what: relations and groups of things. It knows no editor and needs no other package.

Everything about a folder is in its `.canvas/hypergraph.json`, with one line for each relation, group and thing.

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

| File | Job |
|---|---|
| `model.py` | the words: `Edge`, `Thing`, `Kind`, `Statement` |
| `rules.py` | no circles, no thing in two groups |
| `store.py` | reading, writing in one step, one program at a time |
| `library.py` | the four doors |

The id of a file is `fs:` and its path in the folder. A damaged file raises `Damaged` and is never written over;
`keep_aside()` moves it out of the way. Fields and kinds that this version does not know stay in the file.
