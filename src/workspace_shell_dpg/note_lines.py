# Reads the lines of a note as Markdown, and remembers where every letter stands in the text. No window code here.

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from workspace_shell_dpg.markdown import _FENCE, _INSIDE, _RULE

# How big the letters of the six kinds of headings are.
_SIZES = (1.5, 1.3, 1.15, 1.0, 1.0, 1.0)

# How a line may begin.
_HEADING = re.compile(r"\s{0,3}(#{1,6})\s+")
_ITEM = re.compile(r"(\s*)(?:([-*+])|(\d{1,9})([.)]))\s+(?:\[([ xX])\]\s+)?")
_QUOTE = re.compile(r"\s{0,3}(?:>\s?)+")


@dataclass(frozen=True)
class Piece:
    # A part of a line and what is seen of it. Signs that are hidden show nothing.
    start: int
    end: int
    shown: str
    style: str = "text"
    font: str = "plain"


@dataclass(frozen=True)
class Beginning:
    # How a line begins: "", "heading", "list", "numbers", "tasks" or "quote".
    kind: str = ""
    # Where its words begin.
    end: int = 0
    space: str = ""
    # How deep a heading or a quote is, or which number an item has.
    number: int = 0
    # What marks an item, and the place of the tick.
    mark: str = ""
    tick: int = 0
    done: bool = False


@dataclass(frozen=True)
class Styled:
    # A line as it is seen: its pieces, and how it stands on the card. Sizes count from the ordinary letters.
    pieces: tuple[Piece, ...]
    begins: Beginning = Beginning()
    # Whether the beginning is shown as it is written, because the cursor is in it.
    opened: bool = False
    indent: float = 0.0
    size: float = 1.0
    shaded: bool = False
    rule: bool = False


# Find out how a line begins.
@lru_cache(maxsize=4096)
def beginning_of(line: str) -> Beginning:
    if _RULE.match(line):
        return Beginning()
    heading, item, quote = _HEADING.match(line), _ITEM.match(line), _QUOTE.match(line)
    if heading:
        return Beginning("heading", heading.end(), number=len(heading[1]))
    if item:
        kind = "tasks" if item[5] else "list" if item[2] else "numbers"
        mark = item[2] or f"{item[3]}{item[4]}"
        return Beginning(kind, item.end(), item[1], int(item[3] or 0), mark, item.start(5), (item[5] or " ") != " ")
    if quote:
        return Beginning("quote", quote.end(), number=quote[0].count(">"))
    return Beginning()


# Say of every line whether it is text, code, or a fence around code.
def states_of(lines: list[str]) -> list[str]:
    states, fence = [], ""
    for line in lines:
        found = _FENCE.match(line) if "```" in line or "~~~" in line else None
        if fence:
            # The end has at least as many signs, and nothing behind them.
            ends = found is not None and found[1].startswith(fence) and not found[2]
            states.append("fence" if ends else "code")
            fence = "" if ends else fence
        else:
            states.append("fence" if found else "text")
            fence = found[1] if found else ""
    return states


# Read the signs inside a part of a line. What the cursor touches is shown as it is written.
def _inside(text: str, base: int, style: str, font: str, column: int | None, depth: int, out: list[Piece]) -> None:
    # Add a part that is shown as it is.
    def plain(start: int, end: int, style: str = style, font: str = font) -> None:
        if end > start:
            out.append(Piece(base + start, base + end, text[start:end], style, font))

    last = 0
    for one in _INSIDE.finditer(text) if depth < 5 else ():
        start, end = one.span()
        plain(last, start)
        last = end
        opened = column is not None and base + start <= column <= base + end

        # Add the words between two signs, and the signs around them.
        def between(name: str, style: str = style, font: str = font, deeper: bool = True, skip: int = 0) -> None:
            first, final = one.span(name)
            first += skip
            for left, right in ((start, first), (final, end)):
                if left == start and first > final:
                    continue
                if left == final:
                    # The words come before the second sign.
                    if deeper:
                        _inside(text[first:final], base + first, style, font, column, depth + 1, out)
                    else:
                        plain(first, final, style, font)
                if right > left:
                    out.append(Piece(base + left, base + right, text[left:right] if opened else "", "dim", font))

        found = one.groupdict()
        if found["escape"]:
            out.append(Piece(base + start, base + start + 1, text[start] if opened else "", "dim", font))
            plain(start + 1, end)
        elif found["code"]:
            between("inner", "code", "mono", deeper=False)
        elif found["link"]:
            between("link", "link")
        elif found["link"] is not None:
            # A link without words is known by where it leads.
            between("to", "link", deeper=False)
        elif found["wiki"]:
            between("wiki", "link", deeper=False, skip=found["wiki"].rfind("|") + 1)
        elif found["address"]:
            between("address", "link", deeper=False)
        elif found["bold"]:
            between("bold1" if found["bold1"] else "bold2", font="bold")
        elif found["soft"]:
            between("soft1" if found["soft1"] else "soft2", font="soft" if font == "plain" else font)
        else:
            between("struck", "dim")
    plain(last, len(text))


# Say how a line is seen. The column is where the cursor stands, when it is in this line.
@lru_cache(maxsize=8192)
def style_line(line: str, state: str = "text", column: int | None = None) -> Styled:
    whole = Piece(0, len(line), line)
    if state != "text":
        # Away from the cursor a fence only says the language.
        shown = line if state == "code" or column is not None else line.strip().strip("`~").strip()
        pieces = (Piece(0, len(line), shown, "code" if state == "code" else "dim", "mono"),) if line else ()
        return Styled(pieces, shaded=True)
    if _RULE.match(line):
        return Styled((whole,)) if column is not None else Styled((Piece(0, len(line), ""),), rule=True)
    begins, pieces = beginning_of(line), []
    opened = column is not None and column < begins.end
    indent, size, style, font = 0.0, 1.0, "text", "plain"
    if begins.kind == "heading":
        size, style, font, shown = _SIZES[begins.number - 1], "heading", "bold", ""
    elif begins.kind == "quote":
        style, shown = "quote", "│ " * begins.number
    elif begins.kind:
        # Every two spaces before an item move it one step in.
        indent = 0.0 if opened else len(begins.space.expandtabs(4)) / 2
        shown = "• " if begins.kind == "list" else f"{begins.mark} " if begins.kind == "numbers" else "☑ " if begins.done else "☐ "
        style = "dim" if begins.done else "text"
    if begins.end:
        raw = line[: begins.end]
        pieces.append(Piece(0, begins.end, raw if opened else shown, "dim" if opened or begins.kind == "quote" else "text", font))
    _inside(line[begins.end :], begins.end, style, font, column, 0, pieces)
    return Styled(tuple(pieces), begins, opened, indent, size)


# Give the words of a line without any signs.
@lru_cache(maxsize=4096)
def plain_words(line: str) -> str:
    styled = style_line(line)
    return "".join(piece.shown for piece in styled.pieces if piece.start >= styled.begins.end)
