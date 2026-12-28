"""Copying only the chosen pieces of a file, with the right indentation."""

import json
from pathlib import Path

import pytest

from hypergraph_library.choosing import words_of
from hypergraph_library.pieces import pieces_of

PAGE = """<body>
  <ul id="menu">
    <li>Home</li>
    <li>
      <a href="x">About</a> us
    </li>
    <li>Shop</li>
  </ul>
  <p>End</p>
</body>
"""


# Copy the pieces with these first words, each with everything in it, but without some others.
def copied(name, text, *wanted, without=()):
    found = pieces_of(Path(name), text)

    # Find pieces by how they begin, with all that is in them.
    def those(beginnings):
        tops = [next(one for one in found.all() if found.text_of(one).startswith(words)) for words in beginnings]
        return {one for one in found.all() if one in tops or any(outer in tops for outer in one.around())}

    return words_of(found, those(wanted) - those(without))


# What is complete stays as it is, and begins at the left edge.
def test_complete_pieces():
    assert copied("a.html", PAGE, "<ul") == PAGE[PAGE.index("<ul") : PAGE.index("  <p")].replace("\n  ", "\n").rstrip()
    assert copied("a.html", PAGE, "<li>Home", "<li>Shop") == "<li>Home</li>\n<li>Shop</li>"
    assert copied("a.html", PAGE, "<body") == PAGE.rstrip()
    assert copied("a.html", PAGE) == ""


# Rows that are left out take their line with them.
def test_html_without_some():
    assert copied("a.html", PAGE, "<ul", without=["<li>\n", "<li>Shop"]) == '<ul id="menu">\n  <li>Home</li>\n</ul>'
    assert copied("a.html", PAGE, "<ul", without=["<li>Home", "<li>\n", "<li>Shop"]) == '<ul id="menu">\n</ul>'
    assert copied("a.html", PAGE, "<li>\n", without=["<a"]) == "<li>\n  us\n</li>"


# A row whose surrounding row is left out moves out.
def test_holes_close():
    found = pieces_of(Path("a.html"), PAGE)
    chosen = {one for one in found.all() if found.text_of(one).startswith(("<body", "<li>Home", "<li>Shop", "Home", "Shop"))}
    assert words_of(found, chosen) == "<body>\n  <li>Home</li>\n  <li>Shop</li>\n</body>"
    assert copied("a.html", PAGE, "<li>Home", "<p>") == "<li>Home</li>\n<p>End</p>"


# JSON has a comma between two values, and none after the last.
@pytest.mark.parametrize("text", [
    '{"a": 1, "b": [1, 2, 3], "c": {"d": null}}',
    '{\n  "a": 1,\n  "b": [\n    1,\n    2,\n    3\n  ],\n  "c": {\n    "d": null\n  }\n}\n',
])
def test_json(text):
    assert json.loads("{" + copied("a.json", text, '"a"', '"c"') + "}") == {"a": 1, "c": {"d": None}}
    assert json.loads("{" + copied("a.json", text, '"b"', without=["3"]) + "}") == {"b": [1, 2]}
    assert json.loads("{" + copied("a.json", text, '"b"', without=["2"]) + "}") == {"b": [1, 3]}
    assert json.loads("{" + copied("a.json", text, '"b"', without=["1", "2", "3"]) + "}") == {"b": []}


# Comments in JSON do not swallow anything, and commas stand behind values.
def test_json_with_comments():
    text = '{\n  "a": [\n    1, // one\n    2, 3\n  ]\n}'
    assert copied("a.json", text, '"a"', without=["// one"]) == '"a": [\n  1,\n  2, 3\n]'
    assert copied("a.json", text, '"a"', without=["2"]) == '"a": [\n  1, // one\n  3\n]'
    assert copied("a.json", text, '"a"', without=["2", "3"]) == '"a": [\n  1 // one\n]'


# YAML means the same after copying.
def test_yaml():
    text = "shop:\n  items:\n    - apple\n    - kind: pear\n      size: 3\n    - plum\n  list: [1, 2, 3]\n"
    assert copied("a.yaml", text, "items", without=["- apple"]) == "items:\n  - kind: pear\n    size: 3\n  - plum"
    assert copied("a.yaml", text, "items", without=["kind", "- plum"]) == "items:\n  - apple\n  - size: 3"
    assert copied("a.yaml", text, "kind", "size") == "kind: pear\nsize: 3"
    assert copied("a.yaml", text, "list", without=["2"]) == "list: [1, 3]"
    assert copied("a.yaml", text, "shop", without=["items"]) == "shop:\n  list: [1, 2, 3]"


# Very deep files do not stop the program.
def test_very_deep():
    text = '{"a": ' * 2000 + "1" + "}" * 2000
    found = pieces_of(Path("a.json"), text)
    pieces = list(found.all())
    assert words_of(found, set(pieces)) == text[1:-1]
    assert words_of(found, {pieces[0], pieces[-1]}) == '"a": {"a": 1}'


# A text of several lines keeps its last line break, because in YAML that is a part of it.
def test_yaml_texts_of_several_lines():
    text = "a:\n  - |\n    one\n    two\n  - three\n"
    assert copied("a.yaml", text, "a", without=["- three"]) == "a:\n  - |\n    one\n    two\n"
    assert copied("a.yaml", text, "a") == text.rstrip()


# Some people write the comma at the beginning of the next line.
def test_commas_in_front():
    text = '{"x": {\n    "a": 1\n   ,"b": 2\n   ,"c": 3\n   ,"d": 4\n}}'
    assert json.loads("{" + copied("a.json", text, '"x"', without=['"c"']) + "}") == {"x": {"a": 1, "b": 2, "d": 4}}
    assert json.loads("{" + copied("a.json", text, '"a"', '"b"', '"d"') + "}") == {"a": 1, "b": 2, "d": 4}
