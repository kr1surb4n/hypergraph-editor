"""Changing, adding, taking out and moving blocks of Python, JavaScript and CSS."""

import ast
from pathlib import Path

import pytest
from test_arranging import added, changed, move, parts, piece

from hypergraph_library.arranging import CannotArrange, inserted, own_words, pasted, without
from hypergraph_library.pieces import pieces_of

CODE = '''import os

LIMIT = 3  # most


# Say hello.
def hello(name):
    """Say it."""
    if name:
        # Once.
        print(name)
    elif os:
        go()
    else:
        text = """a
  b"""
    return 2


class Shop:
    size = 1

    def open(self):
        return 1

    def close(self): return 2
'''
SCRIPT = """import {a} from "x";

// About f.
function f(a) {
  if (a) {
    b();
  } else if (c) {
    d();
  } else {
    e();
  }
  return a;
}

class A {
  size = 1;

  open() { return 1; }
}
"""
STYLE = """/* top */
.a { color: red; top: 0 }

.b {
  left: 1px;
}

@media print {
  .a { color: blue }
}
"""
PAGE = "<style>\n  .a { top: 0 }\n</style>\n<script>\n  f();\n</script>\n<p>x</p>\n"


# Take pieces out with all that is in them.
def cut(name, text, *words):
    found = parts(name, text)
    tops = [piece(found, one) for one in words]
    return without(found, {one for one in found.all() if one in tops or any(around in tops for around in one.around())})


# A block offers its first line, everything else its words.
def test_own_words():
    for name, text, start, words in (
        ("a.py", CODE, "def hello", "def hello(name)"), ("a.py", CODE, "LIMIT", "LIMIT = 3"), ("a.py", CODE, "elif", "elif os"), ("a.py", CODE, "class", "class Shop"),
        ("a.js", SCRIPT, "function", "function f(a)"), ("a.js", SCRIPT, "else if", "else if (c)"), ("a.js", SCRIPT, "b()", "b()"), ("a.js", SCRIPT, "size", "size = 1"),
        ("a.css", STYLE, ".b", ".b"), ("a.css", STYLE, "color", "color: red"), ("a.css", STYLE, "@media", "@media print"),
    ):  # fmt: skip
        found = parts(name, text)
        assert own_words(found, piece(found, start)) == words
    with pytest.raises(CannotArrange, match="several lines"):
        own_words(parts("a.py", CODE), piece(parts("a.py", CODE), "text ="))


# Only the first line changes, and the block stays.
def test_changing():
    assert changed("a.py", CODE, "def hello", "def greet(name, more=1):") == CODE.replace("hello(name)", "greet(name, more=1)")
    assert changed("a.py", CODE, "elif", "elif not os") == CODE.replace("elif os", "elif not os")
    assert changed("a.py", CODE, "return 2", "return 3") == CODE.replace("    return 2\n\n", "    return 3\n\n")
    assert changed("a.py", "@x\ndef f():\n    pass\n", "@x", "def g()") == "@x\ndef g():\n    pass\n"
    assert changed("a.js", SCRIPT, "b()", "b(1)") == SCRIPT.replace("b();", "b(1);")
    assert changed("a.js", SCRIPT, "else if", "else if (x) {") == SCRIPT.replace("(c)", "(x)")
    assert changed("a.css", STYLE, ".b", ".c:hover") == STYLE.replace(".b", ".c:hover")
    assert changed("a.css", STYLE, "top", "top: 1px") == STYLE.replace("top: 0", "top: 1px")
    for name, text, start, new in (("a.py", CODE, "return 2", "return ="), ("a.py", CODE, "elif", "if x"), ("a.js", SCRIPT, "b()", "b("), ("a.css", STYLE, "color", "nothing")):
        with pytest.raises(CannotArrange):
            changed(name, text, start, new)


# Typing the beginning of a block is enough.
def test_adding():
    assert added("a.py", CODE, "def hello", 2, "x = 1") == CODE.replace("    return 2\n\n", "    x = 1\n    return 2\n\n")
    assert added("a.py", CODE, "def hello", 9, "if x") == CODE.replace("    return 2\n\n", "    return 2\n    if x:\n        pass\n\n")
    assert added("a.py", CODE, "if name", 9, "x()") == CODE.replace("print(name)\n", "print(name)\n        x()\n")
    assert added("a.py", "if a:\n    b()\n", "if a", 1, "else") == "if a:\n    b()\nelse:\n    pass\n"
    assert added("a.py", CODE, None, 1, "import sys") == CODE.replace("import os\n", "import os\nimport sys\n")
    assert added("a.py", CODE, "class", 9, "def last(self)") == CODE + "\n    def last(self):\n        pass\n"
    # The comment above a function stays there.
    assert added("a.py", CODE, None, 4, "x = 1") == CODE.replace("# most\n", "# most\nx = 1\n")
    # A block in one line is opened.
    assert added("a.py", CODE, "def close", 0, "x = 1") == CODE.replace("close(self): return 2", "close(self):\n        x = 1\n        return 2")
    assert added("a.py", "", None, 0, "x = 1") == "x = 1\n"
    assert added("a.js", SCRIPT, "function", 1, "g()") == SCRIPT.replace("  return a;", "  g();\n  return a;")
    assert added("a.js", SCRIPT, "function", 0, "while (x)") == SCRIPT.replace("(a) {\n  if", "(a) {\n  while (x) {\n  }\n  if", 1)
    assert added("a.js", "if (a) {\n  b();\n}\n", "if", 1, "else") == "if (a) {\n  b();\n} else {\n}\n"
    assert added("a.js", "function f() {}\n", "function", 0, "g()") == "function f() {\n  g();\n}\n"
    assert added("a.css", STYLE, ".b", 1, "top: 0") == STYLE.replace("1px;\n", "1px;\n  top: 0;\n")
    assert added("a.css", STYLE, ".a", 2, "left: 0") == STYLE.replace("top: 0 }", "top: 0; left: 0; }")
    assert added("a.css", STYLE, None, 3, ".c") == STYLE.replace("@media", ".c {\n}\n\n@media")
    with pytest.raises(CannotArrange):
        added("a.py", CODE, "LIMIT", 0, "x")


# What is taken out leaves readable code.
def test_taking_out():
    assert cut("a.py", CODE, "def hello") == CODE[: CODE.index("# Say hello")] + CODE[CODE.index("class Shop") :]
    assert cut("a.py", CODE, "return 1") == CODE.replace("return 1", "pass")
    assert cut("a.py", CODE, "elif", "else") == CODE[: CODE.index("    elif")] + CODE[CODE.index("    return 2") :]
    assert cut("a.py", CODE, "print") == CODE.replace("# Once.\n        print(name)", "pass")
    assert cut("a.js", SCRIPT, "b()") == SCRIPT.replace("    b();\n", "")
    assert cut("a.js", SCRIPT, "else {") == SCRIPT.replace(" else {\n    e();\n  }", "")
    assert cut("a.js", SCRIPT, "size") == SCRIPT.replace("  size = 1;\n\n", "")
    assert cut("a.css", STYLE, "top") == STYLE.replace(" top: 0", "")
    assert cut("a.css", STYLE, ".b") == STYLE.replace(".b {\n  left: 1px;\n}\n\n", "")


# Blocks move with their comments, and long strings keep their spaces.
def test_moving():
    text = move("a.py", CODE, ["def hello"], "class", 9)
    ast.parse(text)
    assert text.endswith('close(self): return 2\n\n    # Say hello.\n    def hello(name):\n        """Say it."""\n        if name:\n            # Once.\n            print(name)\n        elif os:\n            go()\n        else:\n            text = """a\n  b"""\n        return 2\n')
    assert move("a.py", CODE, ["go()"], "def open", 0) == CODE.replace("        go()", "        pass").replace("        return 1", "        go()\n        return 1")
    assert move("a.py", CODE, ["def close"], None, 0).startswith("def close(self): return 2\n\n\nimport os\n")
    assert move("a.js", SCRIPT, ["return a"], "else {", 0) == SCRIPT.replace("  return a;\n", "").replace("    e();", "    return a;\n    e();")
    assert move("a.js", SCRIPT, ["function"], None, 9) == SCRIPT.replace(SCRIPT[SCRIPT.index("// About") : SCRIPT.index("class A")], "") + "\n" + SCRIPT[SCRIPT.index("// About") : SCRIPT.index("\nclass A")]
    assert move("a.css", STYLE, [".b"], "@media", 1) == STYLE.replace(".b {\n  left: 1px;\n}\n\n", "").replace("blue }\n", "blue }\n\n  .b {\n    left: 1px;\n  }\n")
    assert move("a.css", STYLE, ["left"], ".a", 0) == STYLE.replace("  left: 1px;\n", "").replace("{ color", "{ left: 1px; color", 1)


# Styles and scripts in a page work the same way, and stay where they belong.
def test_in_a_page():
    assert added("a.html", PAGE, "<style", 1, ".b") == PAGE.replace("0 }\n", "0 }\n\n  .b {\n  }\n")
    assert changed("a.html", PAGE, "f()", "g()") == PAGE.replace("f();", "g();")
    assert cut("a.html", PAGE, ".a") == PAGE.replace("  .a { top: 0 }\n", "")
    for words, outer in ((".a", "<p"), ("<p", "<style"), ("f()", "<style")):
        with pytest.raises(CannotArrange):
            move("a.html", PAGE, [words], outer, 0)


# Copied code fits in at any depth.
def test_pasting():
    found = parts("a.py", CODE)
    outer = piece(found, "def open")
    text = inserted(found, pasted(found, outer, "    for x in y:\n        print(x)\n"), outer, 0).text
    assert text == CODE.replace("        return 1", "        for x in y:\n            print(x)\n        return 1")
    with pytest.raises(CannotArrange):
        pasted(found, outer, "for x in")


# Rows that make no sense at their new place are refused.
def test_refused():
    for name, text, words, outer in (("a.py", CODE, "else", "class"), ("a.js", SCRIPT, "else {", None), ("a.css", STYLE, "left", None), ("a.js", SCRIPT, "return a", "class A"), ("a.py", CODE, "def hello", "if name")):
        with pytest.raises(CannotArrange) as reason:
            move(name, text, [words], outer, 0)
        assert str(reason.value)
    assert pieces_of(Path("a.py"), CODE).broken == []
