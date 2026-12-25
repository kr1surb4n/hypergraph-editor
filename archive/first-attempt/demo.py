"""A tiny folder-to-canvas demo, written to prove the model runs."""

import pathlib
import tempfile
import uuid

import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent / "hypergraph-easy-library" / "src"))

from hypergraph_easy.canvas import Canvas
from hypergraph_easy.store import load, save


def main() -> None:
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "sub").mkdir()
    (d / "a.txt").write_text("x")

    c = Canvas.build(d, canvas_id=str(uuid.uuid4()))
    print("Canvas id:", c.canvas_id)
    print("Nodes:", sorted(e.kind for e in c.elements.values()))

    box = c.element("sub")
    box.presentation.x = 50.0
    c.open(box.id)
    print("Visible after open:", [e.uri for e in c.visible().values()])

    c.relate([box.id, c.element("a.txt").id], "contains", 0, 0)
    print("Relations:", c.relations()[0].members)

    save(c)
    again = load(d)
    print("Saved and reloaded, relations visible:",
          [r.relation_kind for r in again.visible_relations(d)])


if __name__ == "__main__":
    main()