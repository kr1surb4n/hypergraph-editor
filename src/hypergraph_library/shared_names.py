# Follows names that several files of a web page share: classes, ids, variables of styles, and links to files.

from __future__ import annotations

import importlib
import os
import re
from bisect import bisect_right
from collections.abc import Hashable, Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from hypergraph_library.model import NotPossible
from hypergraph_library.patches import Edit, Patch, edit_of
from hypergraph_library.pieces import NoPieces, Pieces, grammar, language_of, open_pieces

LANGUAGES = ("html", "css", "javascript")
_SIGNS = {"class": ".", "id": "#", "variable": "--", "file": ""}

# Folders that hold what others wrote, how many files are read, and how big they may be.
SKIPPED = {"node_modules", "__pycache__"}
MOST_FILES = 3000
MOST_BYTES = 1_000_000

_GOOD = re.compile(r"-?[A-Za-z_\u0080-\U0010ffff][\w-]*")
_WORDS = re.compile(r"\S+")
# What templates fill in is no name.
_FILLED_IN = re.compile(r"\{\{.*?\}\}|\{%.*?%\}|<%.*?%>|<\?.*?\?>", re.S)
_IN_SELECTOR = re.compile(r"\[[^\]]*\]|([.#])(-?[A-Za-z_\u0080-\U0010ffff][\w-]*)")
_VARIABLE = re.compile(r"var\(\s*--([\w-]+)")

# Attributes of HTML that speak of ids, and those that lead to files.
_OF_IDS = {"for", "aria-labelledby", "aria-describedby", "aria-controls", "aria-owns", "list", "form", "headers"}
_OF_FILES = {"href", "src"}

# What scripts call with classes, with an id, with a selector, and with the name of a variable.
_CLASS_CALLS = {"getElementsByClassName", "addClass", "removeClass", "toggleClass", "hasClass"}
_LIST_CALLS = {"add", "remove", "toggle", "contains", "replace"}
_ID_CALLS = {"getElementById"}
_SELECTOR_CALLS = {"querySelector", "querySelectorAll", "closest", "matches", "$", "jQuery", "find"}
_VARIABLE_CALLS = {"getPropertyValue", "setProperty", "removeProperty"}


@dataclass(frozen=True)
class Name:
    # A name that files share. Its kind is class, id, variable or file.
    kind: str
    words: str

    # Write it as CSS does.
    @property
    def shown(self) -> str:
        return _SIGNS[self.kind] + self.words


@dataclass(frozen=True)
class Use:
    # One place where a name stands, counted in letters. Unsure means that it is only a word in some other text.
    path: Path
    start: int
    end: int
    line: int
    # The line it stands in.
    words: str
    sure: bool = True


# A place in a text as (start, end, kind, words, sure). Unsure ones have no kind.
_Spot = tuple[int, int, str, str, bool]


# ---- one text ----


# List the words in a text, without those that templates or scripts fill in. The edges say whether a word may be only a part there.
def _words(text: str, cut_before: bool = False, cut_after: bool = False) -> Iterator[tuple[int, int, str]]:
    text = _FILLED_IN.sub(lambda match: "\0" * len(match[0]), text)
    for match in _WORDS.finditer(text):
        part = (cut_before and match.start() == 0) or (cut_after and match.end() == len(text))
        if not part and "\0" not in match[0]:
            yield match.start(), match.end(), match[0]


# List classes and ids in a selector that a script uses.
def _in_selector(text: str, at: int) -> Iterator[_Spot]:
    for match in _IN_SELECTOR.finditer(text):
        if match[2]:
            yield at + match.start(2), at + match.end(2), "class" if match[1] == "." else "id", match[2], True


# Give the words of a node.
def _text(node: Any) -> str:
    return node.text.decode("utf-8", errors="replace")


# Turn an address in a page into a path beside it, or None when it leads elsewhere.
def _address(words: str) -> str | None:
    path = unquote(re.split(r"[?#]", words.strip())[0])
    return path if path and not re.match(r"[a-zA-Z][\w+.-]*:|//|/|\{|<", path) else None


# Walk through a tree without going deeper than Python likes.
def _walk(root: Any) -> Iterator[Any]:
    waiting = [root]
    while waiting:
        node = waiting.pop()
        yield node
        waiting += reversed(node.children)


# Find the names in a text of one language. Places are counted in bytes.
def _spots(language: str, data: bytes, base: int = 0) -> Iterator[_Spot]:
    known = grammar(language)
    root = importlib.import_module("tree_sitter").Parser(known).parse(data).root_node
    find = {"html": _html_spots, "css": _css_spots, "javascript": _script_spots}[language]
    for node in _walk(root):
        for start, end, kind, words, sure in find(node):
            yield base + start, base + end, kind, words, sure


# Find names in a node of HTML.
def _html_spots(node: Any) -> Iterator[_Spot]:
    if node.type == "raw_text" and node.parent.type in ("style_element", "script_element"):
        yield from _spots("css" if node.parent.type == "style_element" else "javascript", node.text, node.start_byte)
    if node.type != "attribute" or not node.named_child_count:
        return
    name = _text(node.named_children[0]).lower()
    value = next((one for one in _walk(node) if one.type == "attribute_value"), None)
    if value is None:
        return
    words, at = _text(value), value.start_byte
    # Places in a text with other than plain letters have to be counted anew.
    place = lambda letters: at + len(words[:letters].encode("utf-8"))
    if name == "class" or name == "id" or name in _OF_IDS:
        for first, last, word in _words(words):
            yield place(first), place(last), "class" if name == "class" else "id", word, True
    elif name in _OF_FILES:
        if words.startswith("#") and len(words) > 1:
            yield place(1), value.end_byte, "id", words[1:], True
        elif _address(words) is not None:
            yield at, value.end_byte, "file", words, True
    elif name == "style":
        for match in _VARIABLE.finditer(words):
            yield place(match.start(1)), place(match.end(1)), "variable", match[1], True


# Find names in a node of CSS.
def _css_spots(node: Any) -> Iterator[_Spot]:
    if node.type == "class_name" and node.parent.type == "class_selector" or node.type == "id_name":
        # A masked sign means the sign itself.
        words = re.sub(r"\\([^0-9a-fA-F\n])", r"\1", _text(node))
        yield node.start_byte, node.end_byte, "id" if node.type == "id_name" else "class", words, True
    elif node.type == "property_name" and node.text.startswith(b"--"):
        yield node.start_byte + 2, node.end_byte, "variable", _text(node)[2:], True
    elif node.type == "call_expression" and node.child_count > 1:
        called, inside = _text(node.children[0]).lower(), [one for one in node.children[1].children if one.is_named]
        if called == "var" and inside and inside[0].text.startswith(b"--"):
            yield inside[0].start_byte + 2, inside[0].end_byte, "variable", _text(inside[0])[2:], True
        elif called == "url" and inside:
            yield from _css_address(inside[0])
    elif node.type == "import_statement":
        for one in node.children:
            if one.type == "string_value":
                yield from _css_address(one)


# Find the file that a style leads to.
def _css_address(node: Any) -> Iterator[_Spot]:
    words, quoted = _text(node), node.type == "string_value"
    if _address(words.strip("'\"")) is not None:
        yield node.start_byte + quoted, node.end_byte - quoted, "file", words.strip("'\""), True


# Say what a text in a script is about: names of classes, an id, a selector, a variable, or something else.
def _meaning(text: Any) -> str:
    around = text.parent
    if around.type == "arguments" and around.parent is not None and around.parent.type == "call_expression":
        called = around.parent.child_by_field_name("function")
        name = _text(called.child_by_field_name("property") if called.type == "member_expression" else called)
        first = around.named_children[0].id == text.id
        owner = called.child_by_field_name("object") if called.type == "member_expression" else None
        if name in _LIST_CALLS and owner is not None and _text(owner).endswith("classList") or (name in _CLASS_CALLS and first):
            return "class"
        if first and name in (_ID_CALLS | _SELECTOR_CALLS | _VARIABLE_CALLS):
            return "id" if name in _ID_CALLS else "selector" if name in _SELECTOR_CALLS else "variable"
        if name == "setAttribute" and not first:
            attribute = _text(around.named_children[0]).strip("'\"`")
            return attribute if attribute in ("class", "id") else ""
    if around.type in ("assignment_expression", "augmented_assignment_expression") and around.child_by_field_name("right").id == text.id:
        left = around.child_by_field_name("left")
        name = _text(left.child_by_field_name("property")) if left.type == "member_expression" else ""
        return {"className": "class", "id": "id"}.get(name, "")
    return ""


# Find names in a node of JavaScript. Words in other texts are given without a kind, because they may mean anything.
def _script_spots(node: Any) -> Iterator[_Spot]:
    if node.type not in ("string", "template_string"):
        return
    meaning = _meaning(node)
    parts = node.children
    for number, part in enumerate(parts):
        if part.type != "string_fragment":
            continue
        words, at = _text(part), part.start_byte
        place = lambda letters: at + len(words[:letters].encode("utf-8"))
        # Beside something that is filled in stands only a part of a name.
        cut = [0 <= other < len(parts) and parts[other].type in ("template_substitution", "escape_sequence") for other in (number - 1, number + 1)]
        if meaning == "selector":
            for first, last, kind, word, sure in _in_selector(words, 0):
                if not (cut[1] and last == len(words)):
                    yield place(first), place(last), kind, word, sure
        elif meaning in ("class", "id"):
            for first, last, word in _words(words, *cut):
                yield place(first), place(last), meaning, word, True
        elif meaning == "variable":
            if words.startswith("--"):
                yield place(2), part.end_byte, "variable", words[2:], True
        else:
            for match in re.finditer(r"(?<![\w-])-?[A-Za-z_\u0080-\U0010ffff][\w-]*", words):
                if not (cut[1] and match.end() == len(words)) and not (cut[0] and match.start() == 0):
                    yield place(match.start()), place(match.end()), "", match[0], False


# Give the names of a text with places counted in letters.
def _spots_in_letters(text: str, language: str) -> list[_Spot]:
    data = text.encode("utf-8", errors="replace")
    spots = sorted(_spots(language, data))
    if data.isascii():
        return spots
    letters, before, count = {}, 0, 0
    for place in sorted({place for spot in spots for place in spot[:2]}):
        count += len(data[before:place].decode("utf-8", errors="replace"))
        letters[place], before = count, place
    return [(letters[start], letters[end], *rest) for start, end, *rest in spots]


# List the names that stand in a part of a text, each once.
def names_in(text: str, language: str, start: int, end: int) -> list[Name]:
    if language not in LANGUAGES:
        return []
    found = [Name(kind, words) for first, last, kind, words, sure in _spots_in_letters(text, language) if sure and first <= end and last >= start]
    return list(dict.fromkeys(found))


# ---- all files of a folder ----


# Tell one state of a file from another.
def _stamp(path: Path) -> Hashable:
    try:
        about = path.stat()
    except OSError:
        return None
    return about.st_ino, about.st_mtime_ns, about.st_size


class SharedNames:
    # Knows the names in all pages, styles and scripts of a folder and below. Files are read again only when they changed.
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self._known: dict[Path, tuple[Hashable, Pieces, list[_Spot], list[int]]] = {}
        # Whether there were more files than are read.
        self.too_many = False

    # List the files, those of this folder first.
    def files(self) -> list[Path]:
        found: list[Path] = []
        self.too_many = False
        for folder, inside, names in os.walk(self.folder):
            inside[:] = sorted(name for name in inside if not name.startswith(".") and name not in SKIPPED)
            for name in sorted(names):
                path = Path(folder, name)
                if not name.startswith(".") and language_of(path) in LANGUAGES:
                    if len(found) == MOST_FILES:
                        self.too_many = True
                        return found
                    found.append(path)
        return found

    # Read a file, or give None when it cannot be used.
    def _read(self, path: Path) -> tuple[Hashable, Pieces, list[_Spot], list[int]] | None:
        now, known = _stamp(path), self._known.get(path)
        if now is None or now[2] > MOST_BYTES:
            return None
        if known is None or known[0] != now:
            try:
                found = open_pieces(path)
            except NoPieces:
                return None
            lines = [0, *(match.end() for match in re.finditer("\n", found.text))]
            known = self._known[path] = (now, found, _spots_in_letters(found.text, found.language), lines)
        return known

    # Find all places of a name.
    def find(self, name: Name) -> list[Use]:
        uses = []
        for path in self.files():
            read = self._read(path)
            if read is None:
                continue
            _now, found, spots, lines = read
            for start, end, kind, words, sure in spots:
                if self._means(path, kind, words) != name and not (not sure and name.kind in ("class", "id") and words == name.words):
                    continue
                line = bisect_right(lines, start)
                shown = found.text[lines[line - 1] : lines[line] if line < len(lines) else len(found.text)]
                uses.append(Use(path, start, end, line, " ".join(shown.split())[:120], sure))
        return uses

    # Say which name a place means. A link means the file it leads to, as seen from the folder.
    def _means(self, path: Path, kind: str, words: str) -> Name:
        if kind != "file":
            return Name(kind, words)
        return Name("file", os.path.relpath(os.path.normpath(path.parent / (_address(words) or "")), self.folder))

    # Give a name as the whole folder knows it, when it was found in one file.
    def known_as(self, path: Path, name: Name) -> Name:
        return self._means(path, name.kind, name.words)

    # Give the pieces of a file as they were read last.
    def pieces(self, path: Path) -> Pieces | None:
        read = self._read(path)
        return read[1] if read is not None else None

    # Say what speaks against a new name, or nothing.
    def about_new(self, name: Name, new: str) -> str:
        new = _bare(name, new)
        if new == name.words:
            return "That is the old name"
        if not _GOOD.fullmatch(new) and not (name.kind == "variable" and re.fullmatch(r"[\w-]+", new)):
            return "A name has letters, digits, - and _, and does not begin with a digit"
        there = sum(one.sure for one in self.find(Name(name.kind, new)))
        return f"{_SIGNS[name.kind]}{new} is used in {there} place{'s' if there != 1 else ''} already. Afterwards nobody could tell the two apart." if there else ""

    # Prepare another name for some places of a name. Nothing is written yet.
    def rename(self, name: Name, new: str, uses: Iterable[Use]) -> Edit:
        new = _bare(name, new)
        if name.kind == "file":
            raise NotPossible("A file gets another name with “Rename file…” on its card")
        if new == name.words or not (_GOOD.fullmatch(new) or (name.kind == "variable" and re.fullmatch(r"[\w-]+", new))):
            raise NotPossible(self.about_new(name, new) or "This is no name")
        uses = list(uses)
        files = {one.path: self.pieces(one.path) for one in uses}
        gone = next((path.name for path, found in files.items() if found is None), None)
        if gone is not None:
            raise NotPossible(f"“{gone}” cannot be read any more")
        return edit_of(files.values(), [Patch(one.path, one.start, one.end, new) for one in uses])


# Take the sign away that somebody typed in front of a new name.
def _bare(name: Name, new: str) -> str:
    return new.strip().removeprefix("--") if name.kind == "variable" else new.strip()
