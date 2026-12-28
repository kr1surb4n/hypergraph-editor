# Finds the colours of code. Run as a program, it colours one text after another for the text editor.

from __future__ import annotations

import json
import sys
from functools import lru_cache
from typing import Any

# A coloured piece of a line: where it begins, where it ends, and what it is.
Piece = tuple[int, int, str]


# The kinds of words that Pygments knows and how they are shown here. The first that fits counts.
_STYLES = (
    ("Token.Comment", "comment"),
    ("Token.Keyword.Constant", "number"),
    ("Token.Keyword", "keyword"),
    ("Token.Operator.Word", "keyword"),
    ("Token.Literal.String", "string"),
    ("Token.Literal.Number", "number"),
    ("Token.Literal", "number"),
    ("Token.Name.Function", "name"),
    ("Token.Name.Class", "name"),
    ("Token.Name.Tag", "keyword"),
    ("Token.Name.Attribute", "name"),
    ("Token.Name.Decorator", "comment"),
    ("Token.Name.Builtin", "name"),
    ("Token.Generic.Heading", "heading"),
    ("Token.Generic.Subheading", "heading"),
    ("Token.Generic.Inserted", "string"),
    ("Token.Generic.Deleted", "wrong"),
    ("Token.Error", "text"),
)


# Say how a kind of word is shown.
@lru_cache(maxsize=None)
def style_of(kind: Any) -> str:
    name = str(kind)
    return next((style for start, style in _STYLES if name == start or name.startswith(start + ".")), "text")


# Find what can colour a file, by its name or its first line, or None for ordinary text.
def lexer_for(name: str, text: str) -> Any:
    # This library takes a moment to load, so only those pay for it who see code.
    from pygments.lexers import get_lexer_by_name, get_lexer_for_filename, guess_lexer
    from pygments.util import ClassNotFound

    try:
        # A name without a dot in front is the name of a language.
        lexer = get_lexer_by_name(name[1:]) if name.startswith("=") else get_lexer_for_filename(name, text)
    except ClassNotFound:
        try:
            lexer = guess_lexer(text.split("\n", 1)[0]) if text.startswith("#!") else None
        except ClassNotFound:
            lexer = None
    if lexer is None or lexer.aliases[:1] == ["text"]:
        return None
    # The text must stay as it is, also its empty lines.
    lexer.stripnl = lexer.stripall = lexer.ensurenl = False
    return lexer


# Colour a text and give the coloured pieces of each line. Places count from the beginning of the line.
def colour_lines(text: str, lexer: Any) -> list[list[Piece]]:
    lines: list[list[Piece]] = [[]]
    began = 0
    # Asked this way, Pygments leaves every sign at its place.
    for place, kind, words in lexer.get_tokens_unprocessed(text):
        style = style_of(kind)
        for number, piece in enumerate(words.split("\n")):
            if number:
                lines.append([])
                began = place
            if piece and style != "text":
                lines[-1].append((place - began, place - began + len(piece), style))
            place += len(piece) + 1
    # A language may forget the end of a text.
    lines += [[] for _line in range(text.count("\n") + 1 - len(lines))]
    return lines


# Move the colours along with a change: what stood between two places was taken away, and something up to a new place came.
def follow(lines: list[list[Piece]], start: tuple[int, int], end: tuple[int, int], new_end: tuple[int, int]) -> None:
    before = [(first, min(last, start[1]), style) for first, last, style in lines[start[0]] if first < start[1]]
    after = [
        (max(first, end[1]) - end[1] + new_end[1], last - end[1] + new_end[1], style) for first, last, style in lines[end[0]] if last > end[1]
    ]
    if start[0] != new_end[0]:
        lines[start[0] : end[0] + 1] = [before, *([] for _line in range(new_end[0] - start[0] - 1)), after]
        return
    # New letters look like the word that they continue.
    if before and before[-1][1] == start[1] and new_end[1] > start[1]:
        before[-1] = (before[-1][0], new_end[1], before[-1][2])
    if before and after and before[-1][1] == after[0][0] and before[-1][2] == after[0][2]:
        after[0] = (before.pop()[0], *after[0][1:])
    lines[start[0] : end[0] + 1] = [before + after]


# Colour what the editor sends, one text in each line, until it sends no more.
def serve() -> None:
    for request in sys.stdin.buffer:
        name, text = json.loads(request)
        try:
            answer = colour_lines(text, lexer_for(f"={name}", ""))
        except Exception:  # noqa: BLE001 - a fault in one of 500 languages must not end the others
            answer = None
        sys.stdout.buffer.write(json.dumps(answer).encode() + b"\n")
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    serve()


# Colour the words of a piece of a file. Cards are drawn often, so this is remembered.
@lru_cache(maxsize=256)
def coloured_lines(words: str, name: str) -> tuple[tuple[tuple[str, str], ...], ...]:
    lexer = lexer_for(name, words)
    lines = words.split("\n")
    if lexer is None:
        return tuple(((line, "text"),) for line in lines)
    coloured = []
    for line, pieces in zip(lines, [*colour_lines(words, lexer), *([[]] * len(lines))]):
        parts, done = [], 0
        for first, last, style in pieces:
            parts += [(line[done:first], "text"), (line[first:last], style)]
            done = last
        coloured.append(tuple(part for part in [*parts, (line[done:], "text")] if part[0]))
    return tuple(coloured)
