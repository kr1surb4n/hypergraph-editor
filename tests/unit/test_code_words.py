"""Suggestions while a row of code is typed."""

from pathlib import Path

import pytest

from hypergraph_library.code_words import suggest_code
from hypergraph_library.pieces import language_of, pieces_of


# Suggest something for words whose cursor is at the sign |.
def words_for(line, name="a.py", text="def hello_you():\n    help_me = 1\n    help_me += 2\n"):
    return suggest_code(line.replace("|", ""), line.index("|"), pieces_of(Path(name), text), language_of(Path(name)))


# Names from the file and words of the language, the names used most first.
def test_code():
    assert words_for("he|") == ["help_me", "hello_you"]
    assert "while" in words_for("wh|") and words_for("while|") == []
    assert words_for("x = 'he|") == [] and words_for("# he|") == [] and words_for("|") == []
    assert "function" in words_for("fu|", "a.js", "f();")


# Properties and their values in CSS.
@pytest.mark.parametrize(("line", "word"), [("col|", "color"), ("display: fl|", "flex"), ("position: |", "absolute"), ("color: va|", "var(")])
def test_css(line, word):
    assert word in words_for(line, "a.css", ".a { top: 0 }")
