"""Which files of a project use which others, read from the code."""

import pytest
from hypergraph_library.code_links import circles, id_of, links_in, sentences, with_code
from hypergraph_library.whole import Joined, Named, Whole


# Write some files, and give the pairs that are found.
def pairs(top, files):
    for name, text in files.items():
        (top / name).parent.mkdir(parents=True, exist_ok=True)
        (top / name).write_text(text)
    return links_in(top).pairs()


# Python: whole names, dots, modules in packages, a src folder, scripts beside each other.
def test_python(tmp_path):
    assert pairs(tmp_path, {
        "src/shop/__init__.py": "from .cart import Cart\n", "src/shop/cart.py": "import json\nfrom . import tools, nothing\nfrom .deep import inner\n",
        "src/shop/tools.py": "", "src/shop/deep/__init__.py": "", "src/shop/deep/inner.py": "from ..cart import Cart\nfrom ...far import x\n",
        "tests/test_cart.py": "import shop.cart as c\nfrom shop import tools\nfrom shop import Something\n", "run.py": "import helper, numpy.linalg\n", "helper.py": "",
        "other/json.py": "", "other/uses.py": "import json\n", "bad.py": "def (",
    }) == [
        ("other/uses.py", "other/json.py"), ("run.py", "helper.py"), ("src/shop/__init__.py", "src/shop/cart.py"), ("src/shop/cart.py", "src/shop/__init__.py"),
        ("src/shop/cart.py", "src/shop/deep/inner.py"), ("src/shop/cart.py", "src/shop/tools.py"), ("src/shop/deep/inner.py", "src/shop/cart.py"),
        ("tests/test_cart.py", "src/shop/__init__.py"), ("tests/test_cart.py", "src/shop/cart.py"), ("tests/test_cart.py", "src/shop/tools.py"),
    ]  # fmt: skip
    links = links_in(tmp_path)
    assert links.broken == ["bad.py"] and links.outside["run.py"] == {"numpy"} and links.outside["src/shop/cart.py"] == {"json"}


# C and C++: beside, by the end of the path, in folders for headers; not in comments, and not the system's.
def test_c(tmp_path):
    assert pairs(tmp_path, {
        "src/main.c": '#include <stdio.h>\n#include "tool.h"\n  #  include <lib/deep.h>\n// #include "no.h"\n/* #include "no.h" */\n#include "gone.h"\nchar *s = "/*";\n#include <pub.h>\n',
        "src/tool.h": "", "include/lib/deep.h": "", "include/pub.h": "", "src/no.h": "", "src/stdio.h": "",
        "app/a.cpp": '#include "../src/tool.h"\n#include "b.hpp"\n', "app/b.hpp": "",
    }) == [("app/a.cpp", "app/b.hpp"), ("app/a.cpp", "src/tool.h"), ("src/main.c", "include/lib/deep.h"), ("src/main.c", "include/pub.h"), ("src/main.c", "src/tool.h")]  # fmt: skip
    links = links_in(tmp_path)
    assert links.lost == [("src/main.c", "gone.h")] and links.outside["src/main.c"] == {"stdio.h"}


# PHP: files that are included, and classes by their whole, short, other and neighbouring names.
def test_php(tmp_path):
    assert pairs(tmp_path, {
        "index.php": "<h1>it's</h1><?php\nrequire_once __DIR__ . '/lib/start.php';\ninclude 'lib/view.php'; // include 'lib/no.php';\nrequire dirname(__FILE__) . '/lib/last.php';\n",
        "lib/start.php": "<?php\nuse Shop\\Cart;\nuse Shop\\{Money as Coin, Tax};\nuse Psr\\Log\\LoggerInterface;\n$c = new Cart(); $t = 'new Nothing()'; Coin::make();\n",
        "lib/view.php": "", "lib/no.php": "", "lib/last.php": "<?php require dirname(__DIR__) . '/index.php';\n",
        "src/Cart.php": "<?php\nnamespace Shop;\nfinal class Cart extends Base implements Counted, \\Countable { function a(money $m) {} }\n",
        "src/Base.php": "<?php namespace Shop;\nabstract class Base {}\n", "src/Counted.php": "<?php namespace Shop;\ninterface Counted {}\n",
        "src/Money.php": "<?php namespace Shop;\nclass Money {}\n", "src/Tax.php": "<?php namespace Shop;\nclass Tax {}\n", "src/Nothing.php": "<?php\nclass Nothing {}\n",
    }) == [
        ("index.php", "lib/last.php"), ("index.php", "lib/start.php"), ("index.php", "lib/view.php"), ("lib/last.php", "index.php"),
        ("lib/start.php", "src/Cart.php"), ("lib/start.php", "src/Money.php"), ("lib/start.php", "src/Tax.php"),
        ("src/Cart.php", "src/Base.php"), ("src/Cart.php", "src/Counted.php"), ("src/Cart.php", "src/Money.php"),
    ]  # fmt: skip
    assert links_in(tmp_path).outside["lib/start.php"] == {"Psr"}


# Scripts: paths with and without an end, folders, and packages of others.
def test_scripts(tmp_path):
    assert pairs(tmp_path, {
        "a.js": "import x from './b.js'\nconst y = require('./lib')\nimport('./c')\nimport z from 'react'\n// import './no.js'\n", "b.js": "", "c.ts": "import './b.js'", "lib/index.js": "", "no.js": "",
    }) == [("a.js", "b.js"), ("a.js", "c.ts"), ("a.js", "lib/index.js"), ("c.ts", "b.js")]  # fmt: skip


# Hidden folders, and those with the work of others, are left out.
def test_left_out(tmp_path):
    pairs(tmp_path, {".venv/a.py": "", "node_modules/a.js": "", "vendor/a.php": "", "b.py": ""})
    assert list(links_in(tmp_path).files) == ["b.py"]


# Circles are found, also long ones, without help of the length of a chain.
def test_circles():
    assert circles({"a": {"b"}, "b": {"c"}, "c": {"a", "d"}, "d": {"e"}, "e": {"d"}, "f": {"a"}}) == [["a", "b", "c"], ["d", "e"]]
    long = {str(number): {str((number + 1) % 5000)} for number in range(5000)}
    assert len(circles(long)[0]) == 5000


# The code joins the files in the hypergraph, under the ids that they have there, and not twice.
def test_with_code(tmp_path):
    pairs(tmp_path, {"a.py": "import pack.b\nimport c", "pack/__init__.py": "", "pack/b.py": "", "c.py": ""})
    drawn = Whole({"fs:a.py": Named("a.py", "file"), "fs:c.py": Named("c.py", "file")}, {"r": Joined("uses", "relation", ("fs:a.py", "fs:c.py"))})
    whole = with_code(drawn, links_in(tmp_path))
    assert sorted(edge.ends for edge in whole.edges.values()) == [("fs:a.py", "fs:c.py"), ("fs:a.py", "pack//fs:b.py")]
    assert whole.name_of("pack//fs:b.py") == "pack/b.py" and id_of("pack/b.py") == "pack//fs:b.py"


# What stands out is said in plain words.
def test_sentences(tmp_path):
    pairs(tmp_path, {"a.py": "import c, requests", "b.py": "import c", "c.py": "import a", "d.py": ""})
    words = " ".join(words for _kind, words, _ids in sentences(links_in(tmp_path)))
    for part in ("4 files (4 Python) with 3 connections", "c.py (by 2)", "2 files need each other in a circle: a.py, c.py", "connected to no other: d.py", "requests (1)"):
        assert part in words
    assert sentences(links_in(tmp_path / "nothing")) == []


# Opened somewhere inside a project, the files still find each other by the names they have in the whole of it.
def test_inside_a_project(tmp_path):
    whole = tmp_path / "shop" / "db"
    pairs(tmp_path, {
        "shop/__init__.py": "", "shop/db/__init__.py": "", "shop/db/a.py": "from shop.db.b import x\nimport shop.other\nfrom shop.db import c\n", "shop/db/b.py": "", "shop/db/c.py": "", "shop/other.py": "",
        "shop/db/one.c": '#include <db/two.h>\n#include "shop/db/three.h"\n', "shop/db/two.h": "", "shop/db/three.h": "",
    })  # fmt: skip
    assert links_in(whole).pairs() == [("a.py", "b.py"), ("a.py", "c.py"), ("one.c", "three.h"), ("one.c", "two.h")]


# Two files that use each other are a circle, and that is said once.
def test_said_once(tmp_path):
    from hypergraph_library.analysis import analyse_with_code

    pairs(tmp_path, {"a.py": "import b", "b.py": "import a", "bad.py": "def ("})
    words = [one.words for one in analyse_with_code(Whole({}, {}), tmp_path)]
    assert not any("exactly the same" in one for one in words) and sum("a.py, b.py" in one and "circle" in one for one in words) == 1
    assert "1 file could not be read: bad.py." in words
