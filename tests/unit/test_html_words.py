"""Suggestions while a tag is typed."""

from pathlib import Path

import pytest

from hypergraph_library.html_words import suggest, taken
from hypergraph_library.pieces import pieces_of

PAGE = '<style>.big { top: 0 } p.small:hover, #top { top: 1 }</style><p id="one" class="big red">x</p>'


# Suggest something for words whose cursor is at the sign |.
def words_for(line):
    return suggest(line.replace("|", ""), line.index("|"), pieces_of(Path("a.html"), PAGE))


# Names of elements, of fitting attributes, and usual values.
@pytest.mark.parametrize(("line", "first"), [
    ("<ta|", "table"), ("<a hr|", "href"), ("<input |", "type"), ('<input type="ch|', "checkbox"), ('<a target="|"', "_blank"), ("<img a|>", "alt"), ('<p id="x" cl|', "class"),
])  # fmt: skip
def test_first_word(line, first):
    assert words_for(line)[0] == first


# Classes and ids come from the page and its styles. What is there already is not offered again.
def test_from_the_page():
    assert words_for('<p class="|"') == ["big", "red", "small"]
    assert words_for('<p class="red |"') == ["big", "small"]
    assert words_for('<label for="|"') == ["one", "top"]
    assert words_for('<a href="#|"') == ["#one", "#top"]
    assert "class" not in words_for('<p class="a" |')


# Nothing is suggested outside of a tag, for unknown values, and when the word is complete.
def test_nothing_to_suggest():
    for line in ("<p>te|", "wo|", '<p title="|"', "<table|", "<xyzzy|"):
        assert words_for(line) == []


# A taken word replaces what was typed of it. After an attribute the cursor is between the quotes.
def test_taking_a_word():
    assert taken("<ta", 3, "table") == ("<table", 6)
    assert taken("<a hr>", 5, "href") == ('<a href="">', 9)
    assert taken("<input re", 9, "required") == ("<input required", 15)
    assert taken('<p class="big re"', 16, "red") == ('<p class="big red"', 17)
    assert taken('<a hr="x">', 5, "href") == ('<a href="x">', 7)
