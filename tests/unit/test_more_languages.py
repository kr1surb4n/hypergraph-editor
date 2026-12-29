"""C, C++, Java, Rust, bash and XML as rows: what they consist of, and changing them."""

import subprocess
from pathlib import Path

import pytest
from test_arranging import added, changed, move, parts, piece
from test_blocks import cut
from test_pieces import outline

from hypergraph_library.arranging import CannotArrange, change, own_words
from hypergraph_library.pieces import pieces_of

C = """#include <stdio.h>
#define LIMIT 3

/* A point. */
struct point {
    int x;
    char *name;
};

enum color { RED, GREEN };

static int count(int x) {
    int y = 1;
    if (x) {
        y++;
    } else if (y) {
        go();
    } else {
        return 2;
    }
    switch (x) {
    case 1:
        go();
        break;
    default:
        stop();
    }
    for (;;) {
        break;
    }
    return y;
}
"""
CPP = """namespace shop {
template <class T>
class Box : public Base {
public:
    int get() const { return x; }
    void set(int v);
private:
    int x = 0;
};
}
"""
JAVA = """package a.b;
import java.util.List;

public class Shop extends Base {
    private int x = 1;

    @Override
    public int get(int a) {
        if (a > 1) {
            return 1;
        } else {
            go();
        }
        try {
            go();
        } catch (Exception e) {
            stop();
        }
        return x;
    }
}
enum Kind { A, B }
"""
RUST = """use std::io;

#[derive(Debug)]
pub struct Point {
    x: i32,
    y: i32
}

impl Point {
    fn go(&self) -> i32 {
        let a = 1;
        if a > 0 {
            stop();
        } else {
            start();
        }
        match a {
            1 => stop(),
            _ => {
                start();
            }
        }
        self.x
    }
}
"""
BASH = """#!/bin/bash
X=1
# Say hello.
hello() {
  local a=1
  echo "$a" | cat
}
if [ -f a ]; then
  hello
elif true; then
  go
else
  stop
fi
for i in 1 2; do
  echo $i
done
case $1 in
  a) hello ;;
  *)
    stop
    ;;
esac
cat <<E
 kept
E
"""
XML = """<?xml version="1.0"?>
<!-- top -->
<shop id="s">
  <item price='1'>Tea</item>
  <empty/>
  <br>words &amp; more</br>
</shop>
"""
ALL = [("a.c", C), ("a.cpp", CPP), ("a.java", JAVA), ("a.rs", RUST), ("a.sh", BASH), ("a.xml", XML)]


# Keep what is in the first two levels.
def upper(name, text):
    return [one for one in outline(name, text) if one[0] < 2 and one[1] != "attribute"]


def test_c():
    assert upper("a.c", C) == [
        (0, "import", "stdio.h"), (0, "variable", "LIMIT"), (0, "comment", "A point."), (0, "class", "point"), (1, "variable", "x"), (1, "variable", "name"),
        (0, "class", "color"), (1, "variable", "RED"), (1, "variable", "GREEN"), (0, "function", "count"), (1, "variable", "y"), (1, "statement", "if (x)"),
        (1, "statement", "switch (x)"), (1, "statement", "for (;;)"), (1, "statement", "return y"),
    ]  # fmt: skip
    names = [name for _depth, kind, name in outline("a.c", C) if kind == "branch"]
    assert names == ["else if (y)", "else", "case 1", "default"]
    assert outline("a.c", "#ifdef A\nint x;\n#else\nint y;\n#endif\n") == [(0, "statement", "#ifdef A"), (1, "variable", "x"), (1, "branch", "#else"), (2, "variable", "y")]
    assert outline("a.c", "typedef struct { int a; } P;\nint f(void);\n") == [(0, "class", "P"), (1, "variable", "a"), (0, "function", "f")]


# A header is C++ only when it says so.
def test_cpp():
    assert outline("a.cpp", CPP) == [
        (0, "class", "shop"), (1, "class", "Box"), (2, "statement", "public:"), (2, "function", "get"), (3, "statement", "return x"), (2, "function", "set"),
        (2, "statement", "private:"), (2, "variable", "x"),
    ]  # fmt: skip
    assert outline("a.h", CPP) == outline("a.cpp", CPP) and pieces_of(Path("a.h"), "int new, class_;\n").language == "c"


def test_java():
    assert outline("a.java", JAVA) == [
        (0, "import", "a.b"), (0, "import", "java.util.List"), (0, "class", "Shop"), (1, "variable", "x"), (1, "function", "get"), (2, "statement", "if (a > 1)"), (3, "statement", "return 1"),
        (3, "branch", "else"), (4, "statement", "go()"), (2, "statement", "try"), (3, "statement", "go()"), (3, "branch", "catch (Exception e)"), (4, "statement", "stop()"),
        (2, "statement", "return x"), (0, "class", "Kind"), (1, "variable", "A"), (1, "variable", "B"),
    ]  # fmt: skip


def test_rust():
    assert outline("a.rs", RUST) == [
        (0, "import", "std::io"), (0, "comment", "[derive(Debug)]"), (0, "class", "Point"), (1, "variable", "x"), (1, "variable", "y"), (0, "class", "impl Point"), (1, "function", "go"),
        (2, "variable", "a"), (2, "statement", "if a > 0"), (3, "statement", "stop()"), (3, "branch", "else"), (4, "statement", "start()"),
        (2, "statement", "match a"), (3, "branch", "1 => stop()"), (3, "branch", "_ =>"), (4, "statement", "start()"), (2, "statement", "self.x"),
    ]  # fmt: skip


def test_bash():
    assert outline("a.sh", BASH) == [
        (0, "comment", "bin/bash"), (0, "variable", "X"), (0, "comment", "Say hello."), (0, "function", "hello"), (1, "variable", "a"), (1, "statement", 'echo "$a" | cat'),
        (0, "statement", "if [ -f a ]"), (1, "statement", "hello"), (1, "branch", "elif true"), (2, "statement", "go"), (1, "branch", "else"), (2, "statement", "stop"),
        (0, "statement", "for i in 1 2"), (1, "statement", "echo $i"), (0, "statement", "case $1"), (1, "branch", "a)"), (2, "statement", "hello"), (1, "branch", "*)"), (2, "statement", "stop"),
        (0, "statement", "cat <<E kept E"),
    ]  # fmt: skip


def test_xml():
    assert outline("a.xml", XML) == [
        (0, "doctype", "xml version=\"1.0\""), (0, "comment", "top"), (0, "element", "shop#s"), (1, "attribute", "id"), (1, "element", "item"), (2, "attribute", "price"), (2, "text", "Tea"),
        (1, "element", "empty"), (1, "element", "br"), (2, "text", "words"), (2, "text", "&amp;"), (2, "text", "more"),
    ]  # fmt: skip


# Nothing is broken, all places are exact, and a row that gets the words it has stays as it is.
@pytest.mark.parametrize("name, text", ALL)
def test_places_and_own_words(name, text):
    for text in (text, text.replace("\n", "\r\n") if name != "a.sh" else text, text.replace("go", "gó") if name != "a.sh" else text):
        found = pieces_of(Path(name), text)
        assert found.broken == []
        for one in found.all():
            assert found.text_of(one) == found.text_of(one).strip() != "" and all(one.start <= child.start <= child.end <= one.end for child in one.children)
            if one.kind == "attribute":
                continue
            try:
                words = own_words(found, one)
            except CannotArrange:
                continue
            assert change(found, one, words).text == text


# Only the first line changes, and signs at the end stay.
def test_changing():
    assert changed("a.c", C, "static int", "static long count(long x) {") == C.replace("static int count(int x)", "static long count(long x)")
    assert changed("a.c", C, "RED", "BLUE") == C.replace("RED", "BLUE") and changed("a.c", C, "return y", "return 1") == C.replace("return y", "return 1")
    assert changed("a.c", C, "case 1", "case 2") == C.replace("case 1", "case 2") and changed("a.c", C, "#define", "#define LIMIT 4") == C.replace("LIMIT 3", "LIMIT 4")
    assert changed("a.java", JAVA, "@Override", "public long get(int a)") == JAVA.replace("public int get", "public long get")
    assert changed("a.rs", RUST, "self.x", "self.y") == RUST.replace("self.x", "self.y") and changed("a.rs", RUST, "y: i32", "y: u8") == RUST.replace("y: i32", "y: u8")
    assert changed("a.sh", BASH, "if [", "if [ -d b ]") == BASH.replace("-f a", "-d b") and changed("a.sh", BASH, "for", "for i in 3; do") == BASH.replace("in 1 2", "in 3")
    assert changed("a.xml", XML, "<shop", '<store id="s">') == XML.replace("shop", "store") and changed("a.xml", XML, "<br", "<b>") == XML.replace("br>", "b>")
    for name, text, start, new in (("a.c", C, "return y", "return ("), ("a.sh", BASH, "hello()", "hello( {"), ("a.xml", XML, "<item", "<item price=1>Tea"), ("a.java", JAVA, "return x", "return }")):
        with pytest.raises(CannotArrange):
            changed(name, text, start, new)


# Typing the beginning of a block is enough, and lists get their commas.
def test_adding():
    assert added("a.c", C, "static int", 0, "while (x)") == C.replace("    int y = 1;", "    while (x) {\n    }\n    int y = 1;")
    assert added("a.c", C, None, 99, "int more(void)") == C + "\nint more(void) {\n}\n"
    assert added("a.c", C, "struct point", 9, "long z") == C.replace("*name;\n", "*name;\n    long z;\n")
    assert added("a.c", C, "enum", 9, "BLUE") == C.replace("{ RED, GREEN }", "{\n    RED,\n    GREEN,\n    BLUE,\n}")
    assert added("a.c", C, None, 1, "#include <math.h>") == C.replace("stdio.h>\n", "stdio.h>\n#include <math.h>\n")
    assert added("a.c", "", None, 0, "struct s") == "struct s {\n};\n" and added("a.c", "if_();\n", None, 9, "f(1)") == "if_();\nf(1);\n"
    assert added("a.cpp", CPP, "template", 9, "int more()") == CPP.replace("x = 0;\n", "x = 0;\n    int more() {\n    }\n")
    assert added("a.cpp", CPP, "template", 0, "protected:").count("protected:\n") == 1
    assert added("a.java", JAVA, "if (a", 9, "stop()") == JAVA.replace("return 1;\n", "return 1;\n            stop();\n")
    assert added("a.java", JAVA, "if (a", 0, "else if (b)") == JAVA.replace("} else {", "} else if (b) {\n        } else {", 1)
    assert added("a.rs", RUST, "pub struct", 9, "z: u8") == RUST.replace("y: i32\n", "y: i32,\n    z: u8,\n")
    assert added("a.rs", RUST, "match", 1, "2 => go()") == RUST.replace("1 => stop(),\n", "1 => stop(),\n            2 => go(),\n")
    assert added("a.rs", RUST, "impl", 9, "fn more(&self)") == RUST.replace("        self.x\n    }\n", "        self.x\n    }\n\n    fn more(&self) {\n    }\n")
    assert added("a.sh", BASH, "hello()", 9, "if true") == BASH.replace("| cat\n", "| cat\n  if true; then\n    :\n  fi\n")
    assert added("a.sh", "if a; then\n  b\nfi\n", "if", 9, "else") == "if a; then\n  b\nelse\n  :\nfi\n"
    assert added("a.sh", BASH, "case", 1, "b)") == BASH.replace("hello ;;\n", "hello ;;\n  b)\n    ;;\n")
    assert added("a.xml", XML, "<shop", 9, "<br>") == XML.replace("</br>\n", "</br>\n  <br></br>\n")
    with pytest.raises(CannotArrange):
        added("a.xml", XML, None, 9, "<second>")


# What is taken out leaves a file that can still be read.
def test_taking_out():
    assert cut("a.c", C, "struct point") == C[: C.index("/* A")] + C[C.index("enum") :]
    assert cut("a.c", C, "else {") == C.replace(" else {\n        return 2;\n    }", "")
    assert cut("a.rs", RUST, "pub struct") == RUST[: RUST.index("#[")] + RUST[RUST.index("impl") :]
    assert cut("a.sh", BASH, "echo $i") == BASH.replace("echo $i", ":") and cut("a.sh", BASH, "elif") == BASH.replace("elif true; then\n  go\n", "")
    assert cut("a.xml", XML, "<empty") == XML.replace("  <empty/>\n", "")


# Rows move with their comments, and into other depths.
def test_moving():
    assert move("a.c", C, ["return y"], "for", 0) == C.replace("    return y;\n", "").replace("        break;\n    }\n}", "        return y;\n        break;\n    }\n}")
    assert move("a.java", JAVA, ["go()"], "try", 0).count("go();") == 2
    text = move("a.sh", BASH, ["cat <<E"], "hello()", 9)
    assert "  cat <<E\n kept\nE\n}" in text and subprocess.run(["bash", "-n"], input=text, text=True).returncode == 0
    assert move("a.xml", XML, ["<item"], "<br", 9).count("Tea") == 1
    with pytest.raises(CannotArrange):
        move("a.c", C, ["case 1"], None, 0)


# A row behind a condition without braces can be changed, and a command in the background stays there.
def test_rows_in_one_line():
    assert changed("a.c", "int f() {\n    if (x) go();\n    g(); // why\n}\n", "go()", "stop()") == "int f() {\n    if (x) stop();\n    g(); // why\n}\n"
    assert cut("a.sh", "a && { b; c; }\n", "b") == "a && { c; }\n" and cut("a.sh", "run &\nstop\n", "run") == "stop\n"
    assert cut("a.sh", "a && ( b )\nls | while read x; do\n  c\ndone\n", "b", "c") == "a && ( : )\nls | while read x; do\n  :\ndone\n"
    assert move("a.sh", "run &\nstop\n", ["run"], None, 9) == "stop\nrun &\n"
