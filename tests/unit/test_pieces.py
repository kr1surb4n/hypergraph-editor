"""What a file consists of, and finding a part again after the file was edited."""

import subprocess
import sys
from pathlib import Path

import pytest

import hypergraph_library
from hypergraph_library.marks import Mark, find_again, mark_of
from hypergraph_library.pieces import NoPieces, open_pieces, pieces_of

HTML = """<!DOCTYPE html>
<!-- top -->
<ul id="menu" class="big dark">
  <li>Żółw <b>x</b></li>
  <img src=a.png disabled>
</ul>
<style>p { color: red }</style>
<script>function go() {}</script>
"""
CSS = "@import 'a.css';\n.card, #x > p { color: red; margin: 0 }\n@media (max-width: 9px) { p { top: 1px } }\n"
JS = """// top
import a from "b";
export class Shop extends Base { x = 1; go(y) { return y } }
const run = () => 1, two = 2;
const later = async () => { a() };
if (a) { b() } else { c() }
"""
PYTHON = '''"""About."""
import os
LIMIT: int = 1
@deco
class Shop(Base):
    """A shop."""
    y = 2

    def go(self):
        return 1

try:
    f()
except ValueError:
    pass
'''
YAML = "# c\na: 1\nb:\n  - x\n  - k: v\n    l: w\nc: {d: 1, e: [2]}\n"
JSON = '{"a": [1, {"b": null}], "c": "d"}'
MD = "Intro\nmore\n\n# One\n\ntext\n\n```sh\n# no heading\n\nls\n```\n\n## Deep\n\nwords\n\n# Two\n"


# Say the pieces as (depth, kind, name).
def outline(name, text):
    return [(piece.depth, piece.kind, piece.name) for piece in pieces_of(Path(name), text).all()]


def test_html():
    assert outline("a.html", HTML) == [
        (0, "doctype", "html"), (0, "comment", "top"),
        (0, "element", "ul#menu.big.dark"), (1, "attribute", "id"), (1, "attribute", "class"),
        (1, "element", "li"), (2, "text", "Żółw"), (2, "element", "b"), (3, "text", "x"),
        (1, "element", "img"), (2, "attribute", "src"), (2, "attribute", "disabled"),
        (0, "element", "style"), (1, "rule", "p"), (2, "declaration", "color"),
        (0, "element", "script"), (1, "function", "go"),
    ]


# What is embedded stands behind the attributes of its element.
def test_embedded_after_attributes():
    assert outline("a.html", '<style media="x">p { top: 0 }</style>') == [(0, "element", "style"), (1, "attribute", "media"), (1, "rule", "p"), (2, "declaration", "top")]


def test_css():
    assert outline("a.css", CSS) == [
        (0, "at-rule", "@import 'a.css'"), (0, "rule", ".card, #x > p"), (1, "declaration", "color"), (1, "declaration", "margin"),
        (0, "at-rule", "@media (max-width: 9px)"), (1, "rule", "p"), (2, "declaration", "top"),
    ]


def test_javascript():
    assert outline("a.js", JS) == [
        (0, "comment", "top"), (0, "import", "b"), (0, "class", "Shop"), (1, "variable", "x"), (1, "function", "go"), (2, "statement", "return y"),
        (0, "variable", "run, two"), (0, "function", "later"), (1, "statement", "a()"),
        (0, "statement", "if (a)"), (1, "statement", "b()"), (1, "branch", "else"), (2, "statement", "c()"),
    ]


def test_python():
    assert outline("a.py", PYTHON) == [
        (0, "text", "About."), (0, "import", "os"), (0, "variable", "LIMIT"), (0, "class", "Shop"),
        (1, "text", "A shop."), (1, "variable", "y"), (1, "function", "go"), (2, "statement", "return 1"),
        (0, "statement", "try"), (1, "statement", "f()"), (1, "branch", "except ValueError"), (2, "statement", "pass"),
    ]


def test_data():
    assert outline("a.json", JSON) == [(0, "pair", "a"), (1, "item", "1"), (1, "item", ""), (2, "pair", "b"), (0, "pair", "c")]
    assert outline("a.yml", YAML) == [
        (0, "comment", "c"), (0, "pair", "a"), (0, "pair", "b"), (1, "item", "x"), (1, "item", ""), (2, "pair", "k"), (2, "pair", "l"),
        (0, "pair", "c"), (1, "pair", "d"), (1, "pair", "e"), (2, "item", "2"),
    ]


def test_markdown():
    assert outline("a.md", MD) == [
        (0, "paragraph", "Intro"), (0, "section", "One"), (1, "paragraph", "text"), (1, "code", "sh"), (1, "section", "Deep"), (2, "paragraph", "words"), (0, "section", "Two"),
    ]
    assert outline("a.txt", "a\nb\n\n\n# c\n") == [(0, "paragraph", "a"), (0, "paragraph", "# c")]


# Places are exact, also behind letters of several bytes and Windows line breaks.
@pytest.mark.parametrize("name, text", [("a.html", HTML), ("a.css", CSS), ("a.js", JS), ("a.py", PYTHON), ("a.yaml", YAML), ("a.json", JSON), ("a.md", MD)])
def test_places(name, text):
    for text in (text, text.replace("\n", "\r\n"), text.replace("a", "ż😀") if name != "a.py" else text):
        found = pieces_of(Path(name), text)
        for piece in found.all():
            inside = found.text_of(piece)
            assert inside and inside == inside.strip() and piece.line == text[: piece.start].count("\n") + 1
            assert all(piece.start <= child.start <= child.end <= piece.end and child.parent is piece for child in piece.children)
            assert all(one.end <= other.start for one, other in zip(piece.children, piece.children[1:]))
            assert found.at(piece.start).start == piece.start


def test_values():
    find = lambda name, text, wanted: next((found.text[slice(*piece.spans["value"])]) for found in [pieces_of(Path(name), text)] for piece in found.all() if piece.name == wanted)
    assert find("a.html", HTML, "class") == "big dark" and find("a.html", HTML, "src") == "a.png"
    assert find("a.css", CSS, "color") == "red" and find("a.json", JSON, "c") == '"d"' and find("a.yaml", YAML, "a") == "1"
    assert find("a.css", "a { font: 1px  serif !important; }", "font") == "1px  serif !important"
    assert find("a.py", PYTHON, "LIMIT") == "1" and find("a.js", "let a = 1 + 2;", "a") == "1 + 2"


# A broken file has pieces too, and it is said where it is broken.
def test_broken():
    found = pieces_of(Path("a.py"), "def a():\n    pass\n\nclass (:\n\ndef b():\n    pass\n")
    assert {"a", "b"} <= {piece.name for piece in found.all()} and 4 in found.broken
    assert pieces_of(Path("a.py"), PYTHON).broken == []
    assert pieces_of(Path("a.json"), '{"a": }').broken == [1]
    # Very deep files do not stop the program.
    assert sum(1 for _one in pieces_of(Path("a.html"), "<div>" * 3000).all()) == 3000
    assert len(list(pieces_of(Path("a.json"), "[" * 3000 + "]" * 3000).all())) == 2999


def test_refused(tmp_path):
    with pytest.raises(NoPieces, match="xyz"):
        pieces_of(Path("a.xyz"), "")
    (tmp_path / "a.py").write_bytes(b"\0\1")
    for name in ("a.py", "missing.py"):
        with pytest.raises(NoPieces):
            open_pieces(tmp_path / name)
    assert outline("a.py", "") == [] and outline("a.md", "\n\n") == []


# ---- finding again ----


# Mark the piece with this name, edit the text, and look for it. Give the names or texts of what was found.
def again(name, before, wanted, after, which=0):
    old = pieces_of(Path(name), before)
    piece = [one for one in old.all() if one.name == wanted][which]
    mark = Mark.from_record(mark_of(old, piece).as_record())
    new = pieces_of(Path(name), after)
    return [new.text_of(one) for one in find_again(new, mark)]


def test_found_after_edits():
    # Something was put before it, its inside changed, it was moved, renamed, or its class was renamed.
    assert again("a.py", PYTHON, "go", "x = 1\n" + PYTHON) == ["def go(self):\n        return 1"]
    assert again("a.py", PYTHON, "go", PYTHON.replace("return 1", "return 'something else entirely'"))[0].endswith("entirely'")
    assert again("a.py", PYTHON, "go", PYTHON.replace("def go", "def walk")) == ["def walk(self):\n        return 1"]
    assert again("a.py", PYTHON, "go", PYTHON.replace("class Shop", "class Store")) == ["def go(self):\n        return 1"]
    assert again("a.html", HTML, "li", HTML.replace("<li>", '<li class="new">'))[0].startswith("<li class")
    assert again("a.html", HTML, "b", HTML.replace("<b>x</b>", "").replace("</ul>", "<b>x</b></ul>")) == ["<b>x</b>"]


def test_gone_or_unsure():
    two = "class A:\n    def go(self):\n        return 1\n\nclass B:\n    def go(self, far):\n        print('nothing like it at all')\n"
    assert again("a.py", two, "go", two.replace("    def go(self):\n        return 1", "    x = 1")) == []
    items = "<ul><li>a</li><li>a</li><li>b</li></ul>"
    # The second of two that are the same is still the second.
    old = pieces_of(Path("a.html"), items)
    second = [one for one in old.all() if one.name == "li"][1]
    assert [one.start for one in find_again(pieces_of(Path("a.html"), " " + items), mark_of(old, second))] == [second.start + 1]
    # Equal cells in equal rows are told apart by what stands beside them, also when a row is new.
    rows = "<table><tr><td>a</td><td>0</td></tr><tr><td>b</td><td>0</td></tr></table>"
    old = pieces_of(Path("a.html"), rows)
    mark = mark_of(old, [one for one in old.all() if old.text_of(one) == "<td>0</td>"][1])
    longer = pieces_of(Path("a.html"), rows.replace("<table>", "<table><tr><td>c</td><td>0</td></tr>"))
    assert [longer.text[: one.start].count("<tr>") for one in find_again(longer, mark)] == [3]
    # It was moved to where two of the same are, so nobody can tell which of them it is.
    assert len(again("a.html", "<p><b>x</b></p>", "b", "<div><b>x</b></div><div><b>x</b></div>")) == 2


# ---- the package ----


# The library itself needs nothing; only pieces do, and they say so.
def test_needs_nothing_before_it_is_used():
    code = "import sys, hypergraph_library; print([m for m in sys.modules if m.startswith('tree_sitter')])"
    assert subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout.strip() == "[]"


def test_command(tmp_path):
    (tmp_path / "a.py").write_text(PYTHON + "def (:\n")
    command = Path(hypergraph_library.__file__).parent / "bin" / "hypergraph"
    run = lambda *words: subprocess.run([command, "pieces", *words], capture_output=True, text=True, env={"HYPERGRAPH_PYTHON": sys.executable, "PATH": "/usr/bin:/bin"})
    done = run(tmp_path / "a.py")
    assert "class Shop" in done.stdout and "\n     9    function go\n" in done.stdout and "line 16" in done.stderr and done.returncode == 0
    refused = run(tmp_path / "none.py")
    assert refused.returncode == 1 and "none.py" in refused.stderr and "Traceback" not in refused.stderr


# An element that cannot hold anything does not hold the comment behind it.
def test_void_elements():
    assert outline("a.html", "<p><br>\n<!-- c --><b>x</b></p>") == [(0, "element", "p"), (1, "element", "br"), (1, "comment", "c"), (1, "element", "b"), (2, "text", "x")]
    found = pieces_of(Path("a.html"), '<img src="a">\n<!-- c -->')
    assert [found.text_of(one) for one in found.roots] == ['<img src="a">', "<!-- c -->"]


# A comment in YAML belongs to what it stands under by its room at the left.
def test_yaml_comments():
    text = "a:\n  - b: 1\n    c: 2\n    # c too\n  # in the list\n# outside\nd: 3\n"
    assert [one for one in outline("a.yaml", text) if one[1] == "comment"] == [(2, "comment", "c too"), (1, "comment", "in the list"), (0, "comment", "outside")]
    found = pieces_of(Path("a.yaml"), text)
    assert found.text_of(found.roots[0]) == text[: text.index("\n# outside")]
