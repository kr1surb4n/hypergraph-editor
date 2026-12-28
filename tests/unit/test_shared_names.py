"""Names that several files share: where they are, and other names for them."""

import os

import pytest
from hypergraph_library.model import NotPossible
from hypergraph_library.shared_names import Name, SharedNames, names_in

PAGE = """<link rel="stylesheet" href="css/a.css">
<ul id="menu" class="big {{ more }} wide"><li class="big">Ä</li></ul>
<label for="menu">x</label><a href="#menu">y</a>
<style>.big { color: var(--main) }</style>
<script>document.querySelector("#menu .big").classList.add('wide');</script>
"""
STYLE = ":root { --main: red; }\n/* .big */\n.big, #menu.wide:hover { color: var(--main, blue); content: '.big'; }\n.bigger { top: 0 }\n"
SCRIPT = """const one = document.getElementById("menu");
one.className = `big item-${1}`;
one.innerHTML = '<b class="big">.</b>';
say("bigger");
"""


# Make a small site with something hidden beside it.
@pytest.fixture
def site(tmp_path):
    for name, text in {"a.html": PAGE, "css/a.css": STYLE, "a.js": SCRIPT, ".old/b.css": ".big {}", "node_modules/c.css": ".big {}"}.items():
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text(text)
    return SharedNames(tmp_path)


# Give places as (file, line, sure).
def places(site, kind, words):
    return [(os.path.relpath(one.path, site.folder), one.line, one.sure) for one in site.find(Name(kind, words))]


# A class is found in the page, in its style and script, and in the other files; comments and other names do not count.
def test_find(site):
    assert places(site, "class", "big") == [
        ("a.html", 2, True), ("a.html", 2, True), ("a.html", 4, True), ("a.html", 5, True),
        ("a.js", 2, True), ("a.js", 3, False), ("css/a.css", 3, True),
    ]  # fmt: skip
    assert places(site, "id", "menu") == [("a.html", 2, True), ("a.html", 3, True), ("a.html", 3, True), ("a.html", 5, True), ("a.js", 1, True), ("css/a.css", 3, True)]
    assert places(site, "variable", "main") == [("a.html", 4, True), ("css/a.css", 1, True), ("css/a.css", 3, True)]
    assert places(site, "file", "css/a.css") == [("a.html", 1, True)]
    # Parts of names that a script puts together, and words of a template, are no names.
    assert not places(site, "class", "item-") and not places(site, "class", "more")


# The names at a place can be asked for, in the order of the text.
def test_names_in():
    start = PAGE.index("<ul")
    assert names_in(PAGE, "html", start, PAGE.index("<li ")) == [Name("id", "menu"), Name("class", "big"), Name("class", "wide")]
    assert names_in(STYLE, "css", STYLE.index("#menu") + 2, STYLE.index("#menu") + 2) == [Name("id", "menu")]
    assert [name.shown for name in names_in(STYLE, "css", 0, 20)] == ["--main"]


# Renaming changes the chosen places in all files, and nothing else.
def test_rename(site, tmp_path):
    name = Name("class", "big")
    edit = site.rename(name, "large", [one for one in site.find(name) if one.sure])
    assert (tmp_path / "a.html").read_text() == PAGE
    edit.do()
    assert (tmp_path / "a.html").read_text() == PAGE.replace("big", "large")
    assert (tmp_path / "css/a.css").read_text() == STYLE.replace(".big,", ".large,")
    assert (tmp_path / "a.js").read_text() == SCRIPT.replace("`big", "`large")
    assert places(site, "class", "large")[0] == ("a.html", 2, True)
    edit.undo()
    assert (tmp_path / "css/a.css").read_text() == STYLE and (tmp_path / "a.html").read_text() == PAGE


# A bad name, a name that is there already, and a file that changed meanwhile are said.
def test_rename_trouble(site, tmp_path):
    name = Name("class", "big")
    uses = site.find(name)
    for bad in ("", "a b", "1a", ".a", "a{"):
        with pytest.raises(NotPossible):
            site.rename(name, bad, uses)
    assert "1 place" in site.about_new(name, "bigger") and site.about_new(name, "other") == ""
    assert site.about_new(name, "big") != ""
    edit = site.rename(name, "large", uses)
    (tmp_path / "a.js").write_text("// other\n")
    with pytest.raises(OSError):
        edit.do()
    assert (tmp_path / "a.html").read_text() == PAGE


# A name with a sign that has to be masked is known by what it means.
def test_masked(tmp_path):
    (tmp_path / "a.css").write_text(".md\\:big { top: 0 }\n")
    (tmp_path / "a.html").write_text('<p class="md:big">x</p>\n')
    site = SharedNames(tmp_path)
    assert places(site, "class", "md:big") == [("a.css", 1, True), ("a.html", 1, True)]
    site.rename(Name("class", "md:big"), "large", site.find(Name("class", "md:big"))).do()
    assert (tmp_path / "a.css").read_text() == ".large { top: 0 }\n"
