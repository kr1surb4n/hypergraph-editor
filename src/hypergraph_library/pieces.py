# Says of what pieces a file consists: elements, rules, functions, pairs, paragraphs. Each knows its exact place.
# Pieces are read from the file each time and saved nowhere.

from __future__ import annotations

import importlib
import re
import stat
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from hypergraph_library.languages import RULES as FIRST_RULES
from hypergraph_library.languages import SUFFIXES, TAGS, Found, block_places, short
from hypergraph_library.more_languages import MORE_RULES
from hypergraph_library.patches import Patch
from hypergraph_library.texts import decode_all, digest

RULES = {**FIRST_RULES, **MORE_RULES}

# Words in several lines that must keep their spaces, as the grammars call them.
_KEEPS_ROOM = {"string", "template_string", "raw_string", "heredoc_redirect", "raw_string_literal", "string_literal", "CDSect"}
# A header with one of these is written in C++.
_IS_CPP = re.compile(r"^\s*(class\s+\w|namespace\b|template\s*<|using\s|(public|private|protected)\s*:)", re.MULTILINE)

# Files bigger than this many bytes are not taken apart.
MOST_BYTES = 5_000_000

# No more than so many broken lines are named.
MOST_BROKEN = 20


class NoPieces(ValueError):
    # Says why a file cannot be taken apart.
    pass


@dataclass(eq=False)
class Piece:
    # A part of a file from "start" up to "end", counted in letters of its text. Two pieces are the same only when they are one.
    kind: str
    name: str
    start: int
    end: int
    # The line it begins in, counted from 1.
    line: int = 1
    # Where its name, its value, or what is inside its tags stands, as far as it has them.
    spans: dict[str, tuple[int, int]] = field(default_factory=dict)
    children: list[Piece] = field(default_factory=list)
    parent: Piece | None = field(default=None, repr=False)

    # List the pieces around it, the nearest first.
    def around(self) -> Iterator[Piece]:
        one = self.parent
        while one is not None:
            yield one
            one = one.parent

    # Say how deep it lies in others.
    @property
    def depth(self) -> int:
        return sum(1 for _one in self.around())


@dataclass
class Pieces:
    # A file that was taken apart, together with everything that is needed to write it the way it was.
    path: Path
    text: str
    language: str
    roots: list[Piece]
    # The lines at which something was not understood.
    broken: list[int]
    encoding: str = "utf-8"
    mark: bytes = b""
    # The content that was read.
    known: str = ""
    # Where words stand that go over several lines and must keep their spaces.
    fixed: list[tuple[int, int]] = field(default_factory=list)

    # List all pieces in the order of the file, each before those in it.
    def all(self) -> Iterator[Piece]:
        waiting = self.roots[::-1]
        while waiting:
            piece = waiting.pop()
            yield piece
            waiting += piece.children[::-1]

    # Give the words of a piece.
    def text_of(self, piece: Piece) -> str:
        return self.text[piece.start : piece.end]

    # Find the smallest piece at a place in the text, or None.
    def at(self, place: int) -> Piece | None:
        found, among = None, self.roots
        while inner := next((one for one in among if one.start <= place < one.end), None):
            found, among = inner, inner.children
        return found

    # Prepare other words for a piece.
    def replace(self, piece: Piece, words: str) -> Patch:
        return Patch(self.path, piece.start, piece.end, words)


# Say in which language a file is written, or None when its pieces are not known.
def language_of(path: Path) -> str | None:
    return SUFFIXES.get(path.suffix.lower())


# Get the parser of a language ready.
@lru_cache
def grammar(language: str) -> Any:
    try:
        tree_sitter = importlib.import_module("tree_sitter")
        module = importlib.import_module(f"tree_sitter_{language}")
        # The package for XML has two grammars.
        return tree_sitter.Language(module.language_xml() if language == "xml" else module.language())
    except ImportError as error:
        raise NoPieces(f"To take {language} apart, install the packages tree-sitter and tree-sitter-{language}") from error


# Read a file and take it apart.
def open_pieces(path: Path) -> Pieces:
    path = Path(path)
    if language_of(path) is None:
        raise NoPieces(f"The pieces of “{path.name}” are not known: nothing is known about “{path.suffix or path.name}” files")
    try:
        about = path.stat()
        # Reading a pipe or a device may wait forever.
        if not stat.S_ISREG(about.st_mode):
            raise NoPieces(f"“{path.name}” is no ordinary file")
        if about.st_size > MOST_BYTES:
            raise NoPieces(f"“{path.name}” is too big (more than {MOST_BYTES // 1_000_000} MB)")
        data = path.read_bytes()
    except OSError as error:
        raise NoPieces(f"Cannot open “{path.name}”: {error.strerror or error}") from error
    try:
        text, encoding, mark = decode_all(data)
        if mark + text.encode(encoding) != data:
            raise ValueError
    except ValueError:
        raise NoPieces(f"“{path.name}” is not text, or could not be saved exactly as it is") from None
    found = pieces_of(path, text)
    found.encoding, found.mark, found.known = encoding, mark, digest(data)
    return found


# Take a text apart. The name says in which language it is.
def pieces_of(path: Path, text: str) -> Pieces:
    language = language_of(path)
    if language is None:
        raise NoPieces(f"The pieces of “{path.name}” are not known: nothing is known about “{path.suffix or path.name}” files")
    if path.suffix.lower() == ".h" and _IS_CPP.search(text):
        language = "cpp"
    if language not in RULES:
        roots = _sections(text, headings=language == "markdown")
        _count_lines(text, roots)
        return Pieces(path, text, language, roots, [])
    # What no file can hold is replaced letter by letter, so that places stay right.
    data = text.encode("utf-8", errors="replace")
    fixed: list[tuple[int, int]] = []
    roots, broken = _parse(language, data, 0, fixed)
    # Words that only describe are moved with their block; all others in several lines keep their spaces.
    described = {place for one in _flat(roots) if one.kind == "text" and language not in TAGS for place in one.spans.get("value", ())}
    fixed = [(first, last) for first, last in fixed if not any(first < place < last for place in described)] if described and fixed else fixed
    if fixed and not data.isascii():
        fixed = [(len(data[:first].decode("utf-8")), len(data[:last].decode("utf-8"))) for first, last in fixed]
    _in_letters(data, roots)
    if language == "yaml":
        _comments_out(text, roots)
    _count_lines(text, roots)
    return Pieces(path, text, language, roots, sorted(set(broken))[:MOST_BROKEN], fixed=fixed)


# Find the pieces in some bytes that begin at a place of the file. Give them, and the broken lines.
def _parse(language: str, data: bytes, base: int, fixed: list[tuple[int, int]], first_line: int = 1) -> tuple[list[Piece], list[int]]:
    tree_sitter, rule = importlib.import_module("tree_sitter") if grammar(language) else None, RULES[language]
    root = tree_sitter.Parser(grammar(language)).parse(data).root_node
    roots: list[Piece] = []
    broken: list[int] = []
    embedding: list[Piece] = []
    # Files can be nested deeper than Python likes to go, so this keeps its own list of what waits.
    waiting = [(root, "", None)]
    while waiting:
        node, around, outer = waiting.pop()
        if node.type == "ERROR" or node.is_missing:
            broken.append(first_line + node.start_point[0])
        found = rule(node, around)
        behind = outer
        if node.type in _KEEPS_ROOM and node.start_point[0] != node.end_point[0]:
            fixed.append((base + node.start_byte, base + node.end_byte))
        if found is not None:
            if language in ("python", "javascript", "css"):
                found.spans.update(block_places(node, found))
            piece = _piece(found, node if found.only is None else found.only, data, base)
            # Something that is only missing has no place.
            if piece.end > piece.start:
                piece.parent = outer
                (outer.children if outer is not None else roots).append(piece)
                outer = piece
            if found.embedded is not None:
                words, other = found.embedded
                inner, more = _parse(other, words.text, base + words.start_byte, fixed, first_line + words.start_point[0])
                broken += more
                for one in inner:
                    one.parent = outer
                outer.children += inner
                embedding.append(outer)
        inside = found.inside if found is not None and found.inside is not None else node
        # Signs are looked at only where something is broken.
        children = inside.children if inside.has_error else inside.named_children
        only = found.only.id if found is not None and found.only is not None else None
        waiting += [(child, inside.type, outer if only in (None, child.id) else behind) for child in reversed(children)]
    # What is embedded was put in before the attributes, so the order of the file is made again.
    for piece in embedding:
        piece.children.sort(key=lambda one: one.start)
    return roots, broken


# Make a piece from what was found. Empty room at its end does not belong to it.
def _piece(found: Found, node: Any, data: bytes, base: int) -> Piece:
    start, end = found.start if found.start is not None else node.start_byte, found.end or node.end_byte
    if found.end is not None:
        # Only a sign is added, so there is no room at the end.
        spans = {name: (base + first, base + last) for name, (first, last) in found.spans.items()}
        return Piece(found.kind, found.name, base + start, base + end, spans=spans)
    words = data[start:end]
    end -= len(words) - len(words.rstrip())
    start += len(words) - len(words.lstrip()) if end > start else 0
    spans = {name: (base + first, base + max(first, min(last, end))) for name, (first, last) in found.spans.items()}
    return Piece(found.kind, found.name, base + start, base + end, spans=spans)


# Turn places counted in bytes into places counted in letters.
def _in_letters(data: bytes, roots: list[Piece]) -> None:
    if data.isascii():
        return
    pieces = list(_flat(roots))
    places = sorted({place for one in pieces for place in (one.start, one.end, *(place for span in one.spans.values() for place in span))})
    letters, before, count = {}, 0, 0
    for place in places:
        count += len(data[before:place].decode("utf-8"))
        letters[place], before = count, place
    for one in pieces:
        one.start, one.end = letters[one.start], letters[one.end]
        one.spans = {name: (letters[first], letters[last]) for name, (first, last) in one.spans.items()}


# Say how many letters stand before a place in its line.
def _column(text: str, place: int) -> int:
    return place - text.rfind("\n", 0, place) - 1


# Take comments out of the pieces above them when they stand further left. The parser of YAML puts them there.
def _comments_out(text: str, roots: list[Piece]) -> None:
    comments = sorted((one for one in _flat(roots) if one.kind == "comment" and one.parent is not None), key=lambda one: one.start)
    # The last one first, so that the others are the last in their pieces when it is their turn.
    for comment in reversed(comments):
        column = _column(text, comment.start)
        if text[comment.start - column : comment.start].strip():
            continue
        while (outer := comment.parent) is not None and outer.children[-1] is comment and column <= _column(text, outer.start):
            outer.children.pop()
            outer.end = len(text[outer.start : comment.start].rstrip()) + outer.start
            outer.spans = {name: (first, min(last, outer.end)) for name, (first, last) in outer.spans.items()}
            comment.parent = outer.parent
            beside = outer.parent.children if outer.parent is not None else roots
            place = len(beside)
            while beside[place - 1] is not outer:
                place -= 1
            beside.insert(place, comment)


# Write down in which line each piece begins.
def _count_lines(text: str, roots: list[Piece]) -> None:
    place, line = 0, 1
    for one in sorted(_flat(roots), key=lambda one: one.start):
        line += text.count("\n", place, one.start)
        place, one.line = one.start, line


# List pieces and all that is in them.
def _flat(roots: list[Piece]) -> Iterator[Piece]:
    waiting = list(roots)
    while waiting:
        piece = waiting.pop()
        yield piece
        waiting += piece.children


# ---- words ----

_HEADING = re.compile(r" {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*\r?$")
_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})[ \t]*([^`\r\n]*)")


# Take plain words apart: paragraphs, and for Markdown also sections and blocks of code.
def _sections(text: str, headings: bool) -> list[Piece]:
    roots: list[Piece] = []
    # The sections that are open now, with the number of signs before their names.
    open_ones: list[tuple[int, Piece]] = []
    block: Piece | None = None
    fence, place = "", 0

    # Put a piece where it belongs.
    def put(piece: Piece) -> Piece:
        piece.parent = open_ones[-1][1] if open_ones else None
        (piece.parent.children if piece.parent is not None else roots).append(piece)
        return piece

    for line in text.splitlines(keepends=True) if "\r" not in text.replace("\r\n", "") else re.findall(r"[^\n]*\n|[^\n]+", text):
        start, end = place + len(line) - len(line.lstrip()), place + len(line.rstrip())
        place += len(line)
        opening, heading = (_FENCE.match(line), _HEADING.match(line.rstrip("\n"))) if headings else (None, None)
        if fence:
            # Only the same signs, and at least as many, close a block of code.
            closes = opening is not None and opening[1].startswith(fence) and not opening[2].strip()
            fence = "" if closes else fence
        elif end <= start:
            block = None
            continue
        elif opening is not None:
            fence, block = opening[1], put(Piece("code", short(opening[2]), start, end))
        elif heading is not None:
            level = len(heading[1])
            while open_ones and open_ones[-1][0] >= level:
                open_ones.pop()
            name = heading[2] or ""
            first = place - len(line) + max(heading.start(2), 0)
            block = None
            open_ones.append((level, put(Piece("section", short(name), start, end, spans={"name": (first, first + len(name))}))))
        elif block is None or (block.kind == "code"):
            block = put(Piece("paragraph", short(line), start, end))
        # Whatever is open reaches up to here, but not over empty lines.
        if end > start:
            for piece in (block, *(piece for _level, piece in open_ones)):
                if piece is not None:
                    piece.end = max(piece.end, end)
    return roots
