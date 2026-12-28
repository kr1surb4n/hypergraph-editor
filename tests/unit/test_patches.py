"""Changing exactly a part of one or several files, all or none, and taking it back."""

import os
from pathlib import Path

import pytest

from hypergraph_library import NotPossible
from hypergraph_library.patches import Patch, edit_of
from hypergraph_library.pieces import open_pieces


# Two files that belong together: a page and its style.
@pytest.fixture
def page(tmp_path):
    (tmp_path / "a.html").write_bytes(b"\xef\xbb\xbf<p class='x'>Hi</p>\r\n<b>y</b>\r\n")
    (tmp_path / "a.css").write_bytes("/* caf\xe9 */ .x { top: 1px }".encode("latin-1"))
    return tmp_path


# Give the piece with this name.
def piece(found, name):
    return next(one for one in found.all() if one.name == name)


# Read all files as they are.
def contents(folder):
    return {path.name: path.read_bytes() for path in sorted(folder.iterdir())}


# One edit for two files; everything else stays byte for byte, and one step takes it back.
def test_two_files(page):
    before = contents(page)
    html, css = open_pieces(page / "a.html"), open_pieces(page / "a.css")
    value, rule = piece(html, "class").spans["value"], piece(css, ".x").spans["name"]
    edit = edit_of([html, css], [Patch(html.path, *value, "big"), Patch(css.path, *rule, ".big"), html.replace(piece(html, "b"), "<i>\nz</i>")])
    assert contents(page) == before and edit.broken == []
    edit.do()
    assert contents(page) == {
        "a.html": b"\xef\xbb\xbf<p class='big'>Hi</p>\r\n<i>\r\nz</i>\r\n",
        "a.css": "/* caf\xe9 */ .big { top: 1px }".encode("latin-1"),
    }
    edit.undo()
    assert contents(page) == before
    edit.do()
    assert b"big" in contents(page)["a.html"]


# Only what differs is remembered, however much was replaced.
def test_smallest_change(page):
    html = open_pieces(page / "a.html")
    text = html.text_of(piece(html, "p.x"))
    (change,) = edit_of([html], [html.replace(piece(html, "p.x"), text.replace("Hi", "Ho"))]).changes
    assert (change.old, change.new) == (b"i", b"o")
    assert edit_of([html], [html.replace(piece(html, "p.x"), text)]).changes == ()


# A file that somebody changed in the meantime stops everything, in both directions.
def test_somebody_else(page):
    html, css = open_pieces(page / "a.html"), open_pieces(page / "a.css")
    edit = edit_of([html, css], [Patch(html.path, 0, 0, "<!-- -->"), Patch(css.path, 0, 0, "/**/")])
    (page / "a.css").write_text("new")
    before = contents(page)
    with pytest.raises(OSError, match="a.css"):
        edit.do()
    assert contents(page) == before
    (page / "a.css").write_bytes("/* caf\xe9 */ .x { top: 1px }".encode("latin-1"))
    edit.do()
    (page / "a.html").write_text("new")
    before = contents(page)
    with pytest.raises(OSError, match="a.html"):
        edit.undo()
    assert contents(page) == before


# When the second file cannot be written, the first gets its old content back.
@pytest.mark.skipif(os.geteuid() == 0, reason="root may write everything")
def test_all_or_none(page):
    before = contents(page)
    html, css = open_pieces(page / "a.html"), open_pieces(page / "a.css")
    edit = edit_of([html, css], [Patch(html.path, 0, 0, "x"), Patch(css.path, 0, 0, "y")])
    (page / "a.css").chmod(0o400)
    with pytest.raises(OSError):
        edit.do()
    assert contents(page) == before


def test_refused(page):
    html, css = open_pieces(page / "a.html"), open_pieces(page / "a.css")
    for patches, words in (
        ([Patch(html.path, 0, 5, "a"), Patch(html.path, 4, 8, "b")], "overlap"),
        ([Patch(html.path, 5, 9999, "a")], "outside"),
        ([Patch(Path("other"), 0, 0, "a")], "other"),
        ([Patch(css.path, 0, 0, "😀")], "encoding"),
    ):
        with pytest.raises(NotPossible, match=words):
            edit_of([html, css], patches)
    # Several at one place come in the order in which they are given.
    edit = edit_of([css], [Patch(css.path, 0, 0, "1"), Patch(css.path, 0, 0, "2")])
    edit.do()
    assert contents(page)["a.css"].startswith(b"12/*")


# It is said beforehand which sound files would be broken.
def test_would_break(page):
    css = open_pieces(page / "a.css")
    start, _end = piece(css, "top").spans["value"]
    assert edit_of([css], [Patch(css.path, start, start, "} }{")]).broken == [css.path]


# A link stays a link, and the file it leads to is changed.
def test_a_link(page):
    (page / "link.css").symlink_to("a.css")
    css = open_pieces(page / "link.css")
    edit_of([css], [Patch(css.path, *piece(css, "top").spans["value"], "2px")]).do()
    assert (page / "link.css").is_symlink() and b"2px" in (page / "a.css").read_bytes()
