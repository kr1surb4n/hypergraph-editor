"""Changing, adding, taking out and moving pieces of a file."""

import json
from pathlib import Path

import pytest

from hypergraph_library.arranging import CannotArrange, change, inserted, moved, own_words, typed, without
from hypergraph_library.pieces import pieces_of

PAGE = '<body>\n  <ul id="menu">\n    <li>Home</li>\n    <li>Shop</li>\n  </ul>\n  <p>One <b>two</b></p>\n  <br>\n  <div></div>\n</body>\n'
DATA = '{\n  "name": "shop",\n  "items": [1, 2],\n  "more": {\n    "a": true, // yes\n    "b": null\n  },\n  "none": {}\n}\n'
LIST = "name: shop\nitems:\n  - apple # red\n  - kind: pear\n    size: 3\nflow: [1, 2]\nempty:\n"


# Take a text apart.
def parts(name, text):
    return pieces_of(Path(name), text)


# Find the piece that begins with these words.
def piece(found, words):
    return next(one for one in found.all() if found.text_of(one).startswith(words))


# Change a piece and give the new text.
def changed(name, text, words, new):
    found = parts(name, text)
    return change(found, piece(found, words), new).text


# Put typed words into a piece, or into the file when no piece is named.
def added(name, text, outer, index, new):
    found = parts(name, text)
    outer = piece(found, outer) if outer else None
    return inserted(found, [typed(found, outer, new)], outer, index).text


# Move pieces with all in them, and give the new text.
def move(name, text, words, outer, index):
    found = parts(name, text)
    tops = [piece(found, one) for one in words]
    chosen = {one for one in found.all() if one in tops or any(around in tops for around in one.around())}
    result = moved(found, chosen, piece(found, outer) if outer else None, index)
    # The result says where the first moved piece is.
    assert any(one.start == result.start for one in pieces_of(Path(name), result.text).all())
    return result.text


# A row offers its own words only.
def test_own_words():
    for name, text, start, words in (
        ("a.html", PAGE, "<ul", '<ul id="menu">'), ("a.html", PAGE, "<li>Home", "<li>Home"), ("a.html", PAGE, "<br", "<br>"), ("a.html", PAGE, "One", "One"),
        ("a.json", DATA, '"name"', '"name": "shop"'), ("a.json", DATA, '"more"', '"more"'), ("a.json", DATA, "2", "2"),
        ("a.yaml", LIST, "- apple", "apple"), ("a.yaml", LIST, "items", "items"), ("a.yaml", LIST, "name", "name: shop"), ("a.yaml", LIST, "empty", "empty:"),
    ):  # fmt: skip
        found = parts(name, text)
        assert own_words(found, piece(found, start)) == words
    found = parts("a.yaml", "a: |\n  one\n  two\n")
    with pytest.raises(CannotArrange, match="several lines"):
        own_words(found, found.roots[0])


# Elements keep what is in them, and the closing tag follows.
def test_changing_html():
    assert changed("a.html", PAGE, "<ul", '<ol class="x">') == PAGE.replace('<ul id="menu">', '<ol class="x">').replace("</ul>", "</ol>")
    assert changed("a.html", PAGE, "<li>Home", '<li class="on">Start') == PAGE.replace("<li>Home", '<li class="on">Start')
    assert changed("a.html", PAGE, "<li>Home", "<b>Start</b>") == PAGE.replace("<li>Home</li>", "<b>Start</b>")
    assert changed("a.html", PAGE, "<li>Home", "<img src='a'>") == PAGE.replace("<li>Home</li>", "<img src='a'>")
    assert changed("a.html", PAGE, "<br", "<hr") == PAGE.replace("<br>", "<hr>")
    assert changed("a.html", PAGE, "One", "Three") == PAGE.replace("One", "Three")
    assert changed("a.html", "<p>\n</p>", "<p", "<p id=x>") == "<p id=x>\n</p>"
    for words, new in (("<ul", "<br>"), ("<ul", "words"), ("<ul", "<ul>words"), ("<li>Home", "")):
        with pytest.raises(CannotArrange):
            changed("a.html", PAGE, words, new)


# JSON gets its quotes, and stays JSON.
def test_changing_json():
    assert changed("a.json", DATA, '"name"', "title: my shop") == DATA.replace('"name": "shop"', '"title": "my shop"')
    assert changed("a.json", DATA, '"name"', '"name": [1, {"x": 2}]') == DATA.replace('"shop"', '[1, {"x": 2}]')
    assert changed("a.json", DATA, '"more"', "less") == DATA.replace('"more"', '"less"')
    assert changed("a.json", DATA, "2", "two") == DATA.replace("2]", '"two"]')
    assert changed("a.json", '{"a": 1}', '"a"', "b") == '{"b": null}'
    assert changed("a.json", '{"a": 1}', '"a"', 'say: a "b"') == '{"say": "a \\"b\\""}'


# YAML changes names and values, and refuses what would mean something else.
def test_changing_yaml():
    assert changed("a.yaml", LIST, "- apple", "plum") == LIST.replace("apple", "plum")
    assert changed("a.yaml", LIST, "items", "things") == LIST.replace("items", "things")
    assert changed("a.yaml", LIST, "empty", "empty: no") == LIST.replace("empty:", "empty: no")
    assert changed("a.yaml", LIST, "kind", "kind: 'a: b'") == LIST.replace("pear", "'a: b'")
    # A name alone has no value yet.
    assert changed("a.yaml", LIST, "name", "just words") == LIST.replace("name: shop", "just words:")
    for words, new in (("name", "name: [1"), ("name", "a: b: c"), ("- kind", "x")):
        with pytest.raises(CannotArrange):
            changed("a.yaml", LIST, words, new)


# New elements stand on lines of their own when the others do.
def test_adding_html():
    assert added("a.html", PAGE, "<ul", 1, "<li>New") == PAGE.replace("    <li>Shop", "    <li>New</li>\n    <li>Shop")
    assert added("a.html", PAGE, "<ul", 2, "<li>New") == PAGE.replace("Shop</li>", "Shop</li>\n    <li>New</li>")
    assert added("a.html", PAGE, "<div", 0, "<i>x") == PAGE.replace("<div></div>", "<div>\n    <i>x</i>\n  </div>")
    assert added("a.html", PAGE, "<div", 0, "words") == PAGE.replace("<div></div>", "<div>words</div>")
    assert added("a.html", PAGE, "<p", 2, "three") == PAGE.replace("two</b>", "two</b> three")
    assert added("a.html", "<p>a</p>\n", None, 1, "<p>b") == "<p>a</p>\n<p>b</p>\n"
    assert added("a.html", "", None, 0, "<p>b") == "<p>b</p>\n"
    with pytest.raises(CannotArrange, match="holds nothing"):
        added("a.html", PAGE, "<br", 0, "x")
    # A paragraph in a paragraph would land beside it.
    with pytest.raises(CannotArrange):
        added("a.html", PAGE, "<p", 1, "<p>x")


# Commas stand between values only.
def test_adding_json():
    assert added("a.json", DATA, None, 0, "x: 1") == DATA.replace('  "name"', '  "x": 1,\n  "name"')
    assert added("a.json", DATA, None, 4, "x: 1") == DATA.replace('"none": {}', '"none": {},\n  "x": 1')
    assert added("a.json", DATA, '"items"', 1, "x") == DATA.replace("[1, 2]", '[1, "x", 2]')
    assert added("a.json", DATA, '"items"', 2, "3") == DATA.replace("[1, 2]", "[1, 2, 3]")
    # The remark stays with its value.
    assert added("a.json", DATA, '"more"', 1, "x: 1") == DATA.replace("// yes\n", '// yes\n    "x": 1,\n')
    assert added("a.json", DATA, '"none"', 0, "x: 1") == DATA.replace("{}", '{\n    "x": 1\n  }')
    assert added("a.json", "[]", None, 0, "1") == "[1]"
    with pytest.raises(CannotArrange, match="value"):
        added("a.json", DATA, '"name"', 0, "x: 1")


# YAML rows are moved in as far as their neighbours.
def test_adding_yaml():
    assert added("a.yaml", LIST, "items", 1, "plum") == LIST.replace("# red\n", "# red\n  - plum\n")
    assert added("a.yaml", LIST, "items", 0, "plum") == LIST.replace("  - apple", "  - plum\n  - apple")
    assert added("a.yaml", LIST, "- kind", 0, "a: 1") == LIST.replace("- kind", "- a: 1\n    kind")
    assert added("a.yaml", LIST, "- kind", 3, "a: 1") == LIST.replace("size: 3", "size: 3\n    a: 1")
    assert added("a.yaml", LIST, "flow", 1, "x") == LIST.replace("[1, 2]", "[1, x, 2]")
    assert added("a.yaml", LIST, "empty", 0, "x") == LIST + "  - x\n"
    assert added("a.yaml", LIST, "empty", 0, "x: 1") == LIST + "  x: 1\n"
    assert added("a.yaml", LIST, None, 4, "x: 1") == LIST.replace("empty:", "empty:\nx: 1")
    assert added("a.yaml", "", None, 0, "x: 1") == "x: 1\n"


# What is taken out leaves neither a hole nor a comma, and everything else stays as it was.
def test_taking_out():
    found = parts("a.json", DATA)
    # Take out the pieces with all that is in them.
    cut = lambda found, *words: without(found, {one for one in found.all() for top in [[piece(found, word) for word in words]] if one in top or set(one.around()) & set(top)})
    assert cut(found, '"none"') == DATA.replace(',\n  "none": {}', "")
    assert cut(found, '"a"') == DATA.replace('    "a": true, // yes\n', "")
    assert json.loads(cut(found, '"name"', '"more"')) == {"items": [1, 2], "none": {}}
    assert cut(parts("a.json", '{"a": 1 , "b": [1,2 ], "c": 3}'), '"c"') == '{"a": 1 , "b": [1,2 ]}'
    assert cut(parts("a.html", PAGE), "<li>Home") == PAGE.replace("    <li>Home</li>\n", "")
    assert cut(parts("a.yaml", LIST), "- apple") == LIST.replace("  - apple # red\n", "")
    assert cut(parts("a.yaml", "\n# x\na: 1\nb: 2\n"), "b") == "\n# x\na: 1\n"
    # Only the row around others is taken out, so they move out.
    found = parts("a.html", PAGE)
    assert without(found, {piece(found, "<ul")}) == PAGE.replace('  <ul id="menu">\n    <li>Home</li>\n    <li>Shop</li>\n  </ul>', "  <li>Home</li>\n  <li>Shop</li>")


# Pieces move within their file, with indentation, commas and remarks.
def test_moving():
    assert move("a.html", PAGE, ["<li>Shop"], "<ul", 0) == PAGE.replace("    <li>Home</li>\n    <li>Shop</li>", "    <li>Shop</li>\n    <li>Home</li>")
    assert move("a.html", PAGE, ["<ul"], "<div", 0) == '<body>\n  <p>One <b>two</b></p>\n  <br>\n  <div>\n    <ul id="menu">\n      <li>Home</li>\n      <li>Shop</li>\n    </ul>\n  </div>\n</body>\n'
    assert move("a.html", PAGE, ["<li>Home", "<li>Shop"], None, 1).endswith("</body>\n<li>Home</li>\n<li>Shop</li>\n")
    text = move("a.json", DATA, ['"name"'], '"more"', 1)
    assert text == DATA.replace('  "name": "shop",\n', "").replace("// yes\n", '// yes\n    "name": "shop",\n')
    assert move("a.json", DATA, ['"a"'], None, 4) == DATA.replace('    "a": true, // yes\n', "").replace('"none": {}', '"none": {},\n  "a": true // yes')
    assert move("a.yaml", LIST, ["- apple"], "items", 3) == LIST.replace("  - apple # red\n", "").replace("size: 3\n", "size: 3\n  - apple # red\n")
    # A pair becomes an item in a list, and an item of the short form gets its sign.
    assert move("a.yaml", LIST, ["name"], "items", 0) == LIST.replace("name: shop\n", "").replace("  - apple", "  - name: shop\n  - apple")
    assert move("a.yaml", LIST, ["2"], "items", 0) == LIST.replace(", 2]", "]").replace("  - apple", "  - 2\n  - apple")
    assert json.loads(move("a.json", '{"a": 1, "b": [2]}', ['"a"'], '"b"', 1)) == {"b": [2, {"a": 1}]}


# What makes no sense is refused in words.
def test_refused_moves():
    for name, text, words, outer in (("a.html", PAGE, "<ul", "<li>Home"), ("a.html", PAGE, "<ul", "<br"), ("a.json", DATA, "1", '"more"'), ("a.yaml", LIST, "- apple", "- kind"), ("a.json", DATA, '"name"', '"name"')):
        with pytest.raises(CannotArrange) as reason:
            move(name, text, [words], outer, 0)
        assert str(reason.value)
    page = "<style>\n  p { top: 0 }\n</style>\n<p>x</p>"
    found = parts("a.html", page)
    for act in (lambda: own_words(found, piece(found, "p {")), lambda: typed(found, piece(found, "<style"), "x"), lambda: without(found, {piece(found, "top")})):
        with pytest.raises(CannotArrange, match="CSS"):
            act()


# What stands between rows and is none itself does not vanish with its neighbour.
def test_nothing_else_vanishes():
    text = "# c\n%YAML 1.1\n---\na: 1\nb: 2\n---\nc: 3\n"
    found = parts("a.yaml", text)
    assert without(found, {piece(found, "a: 1")}) == text.replace("a: 1\n", "")
    assert without(found, {piece(found, "# c")}) == text.replace("# c\n", "")
    assert without(found, {piece(found, "c: 3")}) == text.replace("\nc: 3", "")
    assert without(found, set(found.roots[1:])).split() == ["#", "c", "%YAML", "1.1", "---", "---"]


# In YAML a reference must stand behind the row it refers to.
def test_references():
    text = "base: &b\n  x: 1\nuse: *b\nlist: [*b, 2]\n"
    found = parts("a.yaml", text)
    with pytest.raises(CannotArrange, match="refer"):
        without(found, {found.roots[0], found.roots[0].children[0]})
    with pytest.raises(CannotArrange, match="refer"):
        move("a.yaml", text, ["base"], None, 3)
    assert "use" not in without(found, {found.roots[1]})
