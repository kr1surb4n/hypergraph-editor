"""Pieces of any files, found again and put back."""

import os

import pytest
from hypergraph_library.arranging import CannotArrange
from hypergraph_library.gathered import Gathered, Place, put_back, words_alone
from hypergraph_library.marks import mark_of
from hypergraph_library.pieces import open_pieces, pieces_of

PAGE = '<body>\n  <ul id="menu">\n    <li>Home</li>\n\n    <li>Shop</li>\n  </ul>\n</body>\n'


# Find a piece by its name.
def piece(found, name):
    return next(one for one in found.all() if one.name == name)


# Remember a piece of a file in a folder.
def place(folder, file, name):
    found = open_pieces(folder / file)
    return Place(file, mark_of(found, piece(found, name)))


# Write a file so that its time differs from before.
def write(path, text):
    path.write_text(text)
    os.utime(path, ns=(path.stat().st_mtime_ns + 1000,) * 2)


# The words of a piece stand at the edge, and come back to their old place.
def test_words_alone(tmp_path):
    found = pieces_of(tmp_path / "a.html", PAGE)
    menu = piece(found, "ul#menu")
    words = words_alone(found, menu)
    assert words == '<ul id="menu">\n  <li>Home</li>\n\n  <li>Shop</li>\n</ul>'
    assert put_back(found, menu, words) == PAGE
    assert put_back(found, menu, words.replace("Shop", "Shops")) == PAGE.replace("Shop", "Shops")


# Lines further left than their piece cannot be moved, so nothing is moved.
def test_words_further_left(tmp_path):
    text = 'def f():\n    a = """\nx\n"""\n    return a\n'
    found = pieces_of(tmp_path / "a.py", text)
    a = piece(found, "a")
    assert words_alone(found, a) == 'a = """\nx\n"""'
    assert put_back(found, a, 'a = """\ny\n"""') == text.replace("x", "y")


# What would break the rest of the file is refused; a file that is broken already may be saved.
def test_put_back_refused(tmp_path):
    found = pieces_of(tmp_path / "a.css", "a {\n  top: 0;\n}\nb {\n  top: 1;\n}\n")
    with pytest.raises(CannotArrange):
        put_back(found, piece(found, "a"), "a {\n  top: 0;")


# A changed file shows its new words, and a piece that got another name is still known afterwards.
def test_following(tmp_path):
    write(tmp_path / "a.html", PAGE)
    gathered, menu = Gathered(), place(tmp_path, "a.html", "ul#menu")
    assert gathered.look(tmp_path, menu).line == 2
    assert not gathered.news()
    write(tmp_path / "a.html", "<!-- new -->\n" + PAGE.replace("menu", "bar"))
    assert gathered.news()
    seen = gathered.look(tmp_path, menu)
    assert (seen.line, seen.problem) == (3, "") and 'id="bar"' in seen.words
    assert seen.place.mark.name == "ul#bar"
    # Without the step in between this would be too much at once.
    write(tmp_path / "a.html", '<body>\n  <ul id="bar">\n    <li>Entirely</li>\n    <li>different words</li>\n  </ul>\n</body>\n')
    assert "Entirely" in gathered.look(tmp_path, menu).words


# A piece that is gone, a missing file, and several places that fit are said, and no words are guessed.
def test_problems(tmp_path):
    write(tmp_path / "a.html", "<p>One</p>\n<div><p>One</p></div>\n")
    one = place(tmp_path, "a.html", "p")
    gathered = Gathered()
    write(tmp_path / "a.html", "<b>x</b>\n")
    assert gathered.look(tmp_path, one).problem == "This piece is not in “a.html” any more"
    write(tmp_path / "a.html", "<i><p>One</p></i>\n<i><p>One</p></i>\n")
    seen = gathered.look(tmp_path, one)
    assert "2 places" in seen.problem and [line for line, _words, _place in seen.choices] == [1, 2]
    # A chosen place is no question any more.
    assert gathered.look(tmp_path, seen.choices[1][2]).line == 2
    (tmp_path / "a.html").unlink()
    assert "a.html" in gathered.look(tmp_path, one).problem


# A place can be saved with the canvas and read again. Damaged ones are nothing.
def test_records(tmp_path):
    write(tmp_path / "a.html", PAGE)
    menu = place(tmp_path, "a.html", "ul#menu")
    assert Place.from_record(menu.as_record()) == menu
    assert Place.from_record({"file": "a.html"}) is None and Place.from_record("x") is None
