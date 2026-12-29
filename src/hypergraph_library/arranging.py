# Changes the pieces of files: other words, new pieces, taking out, moving.
# HTML, YAML and JSON are done here; where a row of code may stand is known in "blocks".
# Everything here gives a new text. Whoever asked decides what happens with it.

from __future__ import annotations

import ast
import json
import re
import warnings
from collections.abc import Collection
from dataclasses import dataclass, replace
from pathlib import Path
from xml.parsers import expat

from hypergraph_library.blocks import CODE, NoPlace, check_holds, code_patch, comments_above, language_in, language_of_row, remark_of, typed_code, typed_head
from hypergraph_library.choosing import VALUES, content, indent_of, marked_words_of, moved_in, rest_of, unmarked, with_marks
from hypergraph_library.languages import NAMES, TAGS, VOID
from hypergraph_library.pieces import Piece, Pieces, pieces_of

# A tag at the beginning of some words: its name, its attributes, and what follows.
_TAG = re.compile(r"""<([A-Za-z_][\w:.-]*)((?:"[^"]*"|'[^']*'|[^"'>])*)>(.*)$""", re.DOTALL)


class CannotArrange(ValueError):
    # Says why a change makes no sense.
    pass


@dataclass
class Arranged:
    # A new text, and where in it the piece is that was changed, added or moved.
    text: str
    start: int
    end: int


@dataclass
class Unit:
    # Something that can be put into a file: a pair, an item, or anything of a page. The remark is the comment behind it.
    kind: str
    words: str
    remark: str = ""


# ---- what fits where ----


# Give the name of an element's tag, or of any other piece.
def _name(found: Pieces, piece: Piece) -> str:
    first, last = piece.spans.get("name", (0, 0))
    return found.text[first:last] if piece.kind == "element" else piece.name


# Give the sign with which a value begins that holds others in brackets, or nothing.
def _bracket(found: Pieces, outer: Piece | None) -> tuple[str, int]:
    if outer is not None:
        place = outer.spans.get("value", (outer.end, outer.end))[0]
    else:
        place = min((place for sign in "{[" if (place := found.text.find(sign)) >= 0), default=len(found.text))
    sign = found.text[place : place + 1]
    return (sign, place) if sign in ("{", "[") and (outer is not None or found.language == "json") else ("", place)


# Say whether an element holds nothing by its name. In XML there are no such names.
def _is_void(found: Pieces, name: str) -> bool:
    return found.language == "html" and name.lower() in VOID


# Say what a piece can hold: "pair", "item", "any", "code", or "either" when nothing decides it yet. No piece means the file.
def holds(found: Pieces, outer: Piece | None) -> str:
    if language_in(found, outer) in CODE:
        try:
            check_holds(found, outer)
        except NoPlace as reason:
            raise CannotArrange(str(reason)) from None
        return "code"
    if found.language in TAGS:
        if outer is None:
            return "any"
        name = _name(found, outer)
        if outer.kind != "element" or _is_void(found, name) or "inside" not in outer.spans:
            raise CannotArrange(f"“{outer.name}” holds nothing")
        return "any"
    if outer is not None and outer.kind not in VALUES:
        raise CannotArrange("A comment holds nothing")
    sign, _place = _bracket(found, outer)
    if sign:
        return "pair" if sign == "{" else "item"
    inside = [one for one in (content(outer) if outer is not None else found.roots) if one.kind in VALUES]
    if inside:
        return inside[0].kind
    if found.language == "json" or (outer is not None and "value" in outer.spans):
        raise CannotArrange(f"“{outer.name}” has a value already, so nothing fits into it" if outer is not None else "Nothing fits into this file")
    return "either"


# Say whether what is inside a piece stands in brackets with commas.
def _in_brackets(found: Pieces, outer: Piece | None) -> bool:
    return found.language not in TAGS and bool(_bracket(found, outer)[0])


# ---- words that people type ----


# Write a value so that JSON understands it.
def _json_value(words: str) -> str:
    try:
        json.loads(words)
        return words
    except ValueError:
        return json.dumps(words, ensure_ascii=False)


# Write a pair so that JSON understands it.
def _json_pair(words: str) -> str:
    try:
        if json.loads("{" + words + "}"):
            return words
    except ValueError:
        pass
    name, _colon, value = words.partition(":")
    name = name.strip()
    name = name if len(name) > 1 and name[0] == name[-1] == '"' else json.dumps(name, ensure_ascii=False)
    return f"{name}: {_json_value(value.strip()) if value.strip() else 'null'}"


# Read a typed tag: its name, its attributes, and the words behind it.
def _tag(words: str) -> tuple[str, str, str]:
    match = _TAG.match(words) or _TAG.match(words + ">")
    if match is None:
        raise CannotArrange("This row begins with a tag, such as <li>")
    return match[1], match[2], match[3]


# Close a typed element when that is missing.
def _closed(found: Pieces, words: str) -> str:
    if words.startswith("<!--"):
        return words if words.endswith("-->") else words + " -->"
    if not words.startswith("<") or words.startswith(("<!", "<?")):
        return words
    name, attributes, behind = _tag(words)
    whole = f"<{name}{attributes}>{behind}"
    if _is_void(found, name) or attributes.endswith("/") or re.search(rf"</{re.escape(name)}\s*>\s*$", behind, re.IGNORECASE):
        return whole
    return f"{whole}</{name}>"


# Turn typed words into something that fits into a piece, or into the file.
def typed(found: Pieces, outer: Piece | None, words: str) -> Unit:
    kind, words = holds(found, outer), words.strip()
    if not words:
        raise CannotArrange("Nothing was typed")
    if kind == "code":
        branch, whole = typed_code(found, outer, words)
        return Unit("branch" if branch else _kind_of(found, outer, whole), whole)
    if kind == "any":
        return Unit("any", _closed(found, words))
    if found.language == "json":
        return Unit(kind, _json_pair(words) if kind == "pair" else _json_value(words))
    dashed = re.match(r"-(\s|$)", words) is not None
    if words.startswith("#"):
        return Unit("comment", words)
    if kind == "either":
        kind = "pair" if not dashed and re.search(r":(\s|$)", words) else "item"
    if kind == "item":
        return Unit("item", words if dashed or _in_brackets(found, outer) else f"- {words}")
    return Unit("pair", words if re.search(r":(\s|$)", words) else f"{words}:")


# Say what kind of row some words of code are. In a class or a rule they may mean something else than alone.
def _kind_of(found: Pieces, outer: Piece | None, words: str) -> str:
    language = language_in(found, outer)
    alone = pieces_of(Path(NAMES[language]), words)
    if language == "css" and re.match(r"[\w-]+\s*:[^{]*$", words):
        return "declaration"
    if outer is not None and outer.kind == "class" and words.endswith("}"):
        return "function"
    return next((one.kind for one in alone.roots if one.kind != "comment"), "comment")


# Read copied words, so that they fit into a piece or into the file.
def pasted(found: Pieces, outer: Piece | None, words: str) -> list[Unit]:
    kind = holds(found, outer)
    lines = [line for line in words.strip("\n").split("\n")]
    room = min((len(line) - len(line.lstrip()) for line in lines if line.strip()), default=0)
    words = "\n".join(line[room:] for line in lines).strip()
    if not words:
        raise CannotArrange("Nothing was copied")
    if kind == "any":
        return [Unit("any", words)]
    if kind == "code":
        read = pieces_of(Path(NAMES[language_in(found, outer)]), words)
        kind = _kind_of(found, outer, words)
        # Rows of a class or a rule may look broken when they stand alone; the whole file is checked later.
        if read.broken and kind not in ("declaration", "function", "variable") and not re.match(r"(return|break|continue|elif|else|except|finally|case|yield)\b", words):
            raise CannotArrange("What was copied does not fit here")
        return [Unit(kind, with_marks(read))]
    # Copied rows of JSON have no brackets around them, but a copied value may have.
    for text in ("{" + words + "}", "[" + words + "]") if found.language == "json" else (words,):
        read = pieces_of(found.path, text)
        if read.broken or not read.roots:
            continue
        if found.language == "json":
            try:
                json.loads(text)
            except ValueError:
                continue
        return [_fitting(found, outer, kind, unit) for unit in _units(read, set(read.all()))]
    if found.language == "json" or "\n" in words:
        raise CannotArrange("What was copied does not fit here")
    return [typed(found, outer, words)]


# ---- pieces as units ----


# List everything that goes along with a row: the comments right above it, itself, and the one behind it.
def together(found: Pieces, piece: Piece) -> list[Piece]:
    remark = remark_of(found, piece)
    return [*comments_above(found, piece), piece, *([remark] if remark is not None else [])]


# List the chosen pieces that lie in no other chosen one.
def _tops(found: Pieces, chosen: Collection[Piece]) -> list[Piece]:
    known = {id(one) for one in chosen}
    return [one for one in found.all() if id(one) in known and not any(id(outer) in known for outer in one.around())]


# Add the comments of chosen rows, because they speak about them.
def _with_remarks(found: Pieces, chosen: Collection[Piece]) -> set[Piece]:
    return {*chosen, *(one for top in _tops(found, chosen) for one in together(found, top))}


# Copy the chosen pieces one by one, each with its remark.
def _units(found: Pieces, chosen: set[Piece]) -> list[Unit]:
    units, told = [], set()
    for top in _tops(found, chosen):
        if top in told:
            continue
        inside = {one for one in chosen if one is top or top in one.around()}
        remark = remark_of(found, top)
        remark = remark if remark in chosen else None
        told.add(remark)
        units.append(Unit(top.kind, unmarked(marked_words_of(found, inside)).rstrip("\n"), found.text_of(remark) if remark is not None else ""))
    return units


# Give a unit the form that its new place needs.
def _fitting(found: Pieces, outer: Piece | None, kind: str, unit: Unit) -> Unit:
    brackets, words = _in_brackets(found, outer), unit.words
    if unit.kind not in VALUES:
        return unit
    if unit.kind == "item" and kind == "pair":
        raise CannotArrange("A value without a name does not fit among names")
    dashed = found.language == "yaml" and re.match(r"-(\s|$)", words) is not None
    if unit.kind == "pair" and kind == "item":
        # In a list a pair becomes a small group of its own.
        words = "{" + words + "}" if brackets else "- " + moved_in(words, "", "  ")
    elif unit.kind == "item" and brackets and dashed:
        words = words[1:].strip()
    elif unit.kind == "item" and not brackets and not dashed:
        words = f"- {words}"
    if brackets and found.language == "yaml" and "\n" in words:
        raise CannotArrange("A row of several lines does not fit between brackets")
    return replace(unit, kind="item" if kind == "item" else unit.kind, words=words)


# ---- checking ----


# List the references of a YAML file that stand before the row they refer to, or refer to nothing.
def _lost_references(found: Pieces) -> list[str]:
    if found.language != "yaml":
        return []
    lost = []
    for piece in found.all():
        first, last = piece.spans.get("value", (0, 0))
        words = found.text[first:last]
        if words.startswith("*") and not content(piece) and re.search(rf"&{re.escape(words[1:])}(?![\w-])", found.text[:first]) is None:
            lost.append(words)
    return lost


# Ask Python itself whether it can still read a file that it could read before.
def _still_python(old: str, new: str) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            ast.parse(old)
        except (SyntaxError, ValueError, RecursionError):
            return
        try:
            ast.parse(new)
        except SyntaxError as reason:
            raise CannotArrange(f"Python could not read that any more: {reason.msg}, line {reason.lineno}") from None
        except RecursionError:
            return


# Say why a text is no whole XML, or nothing.
def _xml_problem(text: str) -> str:
    try:
        expat.ParserCreate().Parse(text, True)
    except expat.ExpatError as reason:
        return f"{expat.ErrorString(reason.code)}, line {reason.lineno}"
    return ""


# Refuse a change after which XML could not be read any more.
def _still_xml(old: str, new: str) -> None:
    problem = _xml_problem(new)
    if problem and not _xml_problem(old):
        raise CannotArrange(f"That would break the file: {problem}")


# Say by what a row is known before and after a change: its kind and its first line.
def _known_by(found: Pieces, piece: Piece | None) -> tuple[str, str] | None:
    if piece is None:
        return None
    first, last = piece.spans.get("head", (0, 0))
    if last == 0 and "name" not in piece.spans and language_of_row(found, piece) in CODE:
        # Its name is made of all that is in it.
        return piece.kind, ""
    return piece.kind, found.text[first:last].strip() or piece.name


# Take the new text apart and say no when it is worse than the old one, or when the piece is not where it should be.
def _checked(old: Pieces, new: Arranged, kind: str = "", outer: Piece | None = None) -> Arranged:
    found = pieces_of(old.path, new.text)
    if len(found.broken) > len(old.broken):
        line = next((line for line in found.broken if line not in old.broken), found.broken[0])
        raise CannotArrange(f"That would break the file at line {line}")
    lost = _lost_references(found)
    if len(lost) > len(_lost_references(old)):
        raise CannotArrange(f"Another row refers to this one with “{lost[0]}”, and it has to stand behind it")
    if old.language == "json":
        try:
            json.loads(old.text or "{}")
        except ValueError:
            pass
        else:
            try:
                json.loads(new.text)
            except ValueError as reason:
                raise CannotArrange(f"That would break the file: {reason}") from None
    if old.language == "xml":
        _still_xml(old.text, new.text)
    if old.language == "python":
        _still_python(old.text, new.text)
    if kind:
        piece = next((one for one in found.all() if one.start >= new.start and one.kind != "attribute"), None)
        if piece is None or piece.start != new.start or (kind != "any" and piece.kind != kind):
            raise CannotArrange("That would mean something else than this row")
        # Some elements end by themselves when another one begins.
        if _known_by(found, piece.parent) != _known_by(old, outer):
            raise CannotArrange("That does not fit there: it would land in another row")
    return new


# Say no when a whole new text is worse than the old one.
def still_whole(old: Pieces, text: str) -> None:
    _checked(old, Arranged(text, 0, 0))


# ---- changing ----


# Say whether an element holds nothing but words in one line, so that its row offers all of it.
def _is_leaf(found: Pieces, piece: Piece) -> bool:
    inside, (first, last) = content(piece), piece.spans.get("inside", (0, 0))
    if inside:
        return len(inside) == 1 and inside[0].kind == "text" and "\n" not in found.text_of(inside[0])
    return not found.text[first:last].strip()


# Give the words of a row as they are typed: only its own part when it holds other rows.
def own_words(found: Pieces, piece: Piece) -> str:
    if language_of_row(found, piece) in CODE:
        first, last = piece.spans.get("head", (piece.start, piece.end))
        words = found.text[first:last].rstrip()
        if "\n" in words:
            raise CannotArrange("This row has several lines. The button Text leads to them.")
        return words if "head" in piece.spans else words.rstrip(";, ")
    if piece.kind == "element":
        end = piece.spans.get("inside", (piece.end, piece.end))[0]
        inside = content(piece)
        behind = found.text[end : inside[0].end] if inside and _is_leaf(found, piece) else ""
        # Attributes in several lines are typed in one.
        return re.sub(r"\s*\n\s*", " ", found.text[piece.start : end]) + behind.lstrip()
    if piece.kind in VALUES and content(piece):
        if piece.kind == "item":
            raise CannotArrange("This row only holds others and has no words of its own")
        first, last = piece.spans["name"]
        return found.text[first:last]
    first = piece.spans.get("value", (piece.end, piece.end))[0] if piece.kind == "item" else piece.start
    words = found.text[first : piece.end]
    if "\n" in words:
        raise CannotArrange("This row has several lines. The button Text leads to them.")
    return words


# Give a piece other words. What is in it stays.
def change(found: Pieces, piece: Piece, words: str) -> Arranged:
    # This also refuses what cannot be typed in one line.
    old, words = own_words(found, piece), words.strip()
    if words == old.strip():
        return Arranged(found.text, piece.start, piece.end)
    if not words:
        raise CannotArrange("Nothing was typed. The key Delete takes a row out.")
    start, end, kind = piece.start, piece.end, piece.kind
    if language_of_row(found, piece) in CODE:
        return _changed_code(found, piece, words)
    if piece.kind == "element":
        words, kind = _new_element(found, piece, words), "any"
    elif found.language in TAGS:
        words, kind = _closed(found, words), "any"
    elif piece.kind in VALUES and content(piece):
        first, last = piece.spans["name"]
        name = json.dumps(words.strip('"'), ensure_ascii=False) if found.language == "json" else words.rstrip(":").rstrip()
        words = found.text[start:first] + name + found.text[last:end]
    elif piece.kind in VALUES:
        words = typed(found, piece.parent, words).words
    return _checked(found, Arranged(found.text[:start] + words + found.text[end:], start, start + len(words)), kind, piece.parent)


# Give a row of code other words. A block keeps what is in it.
def _changed_code(found: Pieces, piece: Piece, words: str) -> Arranged:
    language, text = language_of_row(found, piece), found.text
    if "head" in piece.spans:
        first, last = piece.spans["head"]
        room = text[first:last][len(text[first:last].rstrip()) :]
        words = typed_head(language, words) + room
        end = piece.end + len(words) - (last - first)
        new = Arranged(text[:first] + words + text[last:], piece.start, end)
    else:
        if piece.kind == "function" and not words.endswith((";", "}")):
            # A function that is only announced stays so.
            words += ";" * text[piece.start : piece.end].endswith(";")
        # A row behind "if (x)" without braces is typed as if it stood in the block around that.
        holder = next((one for one in piece.around() if "inside" in one.spans or one.kind == "element"), None)
        unit = Unit("comment", typed_code(found, holder, words)[1]) if piece.kind == "comment" else typed(found, holder, words)
        words = moved_in(unit.words, "", indent_of(found, piece))
        # The sign at the end stays as it was.
        last = text[piece.end - 1 : piece.end]
        ended = last if last in (";", ",") else ""
        if language != "python" and "\n" not in words:
            words = words.rstrip(";,") + ended
        new = Arranged(text[: piece.start] + words + text[piece.end :], piece.start, piece.start + len(words))
    checked = _checked(found, new, "any", piece.parent)
    now = next(one for one in pieces_of(found.path, checked.text).all() if one.start == checked.start and one.kind != "attribute")
    if (now.kind == "branch") != (piece.kind == "branch") or (language == "css" and now.kind != piece.kind and piece.kind != "comment"):
        raise CannotArrange("That would mean something else than this row")
    return checked


# Write an element with another tag around what is in it.
def _new_element(found: Pieces, piece: Piece, words: str) -> str:
    name, attributes, behind = _tag(words)
    inside, (first, last) = content(piece), piece.spans.get("inside", (piece.end, piece.end))
    if _is_leaf(found, piece):
        if behind or inside:
            # Room behind the words stays.
            room = found.text[inside[0].end : last] if inside else ""
            closed = _closed(found, f"<{name}{attributes}>{behind}")
            ending = f"</{name}>"
            return closed.removesuffix(ending) + room + ending if closed.endswith(ending) else closed
        blank = found.text[first:last]
        return _closed(found, words).replace(f"></{name}>", f">{blank}</{name}>") if blank else _closed(found, words)
    if behind.strip():
        raise CannotArrange("Words for an element that holds rows get a row of their own")
    if _is_void(found, name):
        raise CannotArrange(f"“{name}” holds nothing, but there are rows in this one")
    # The closing tag follows, when there is one.
    closing = found.text[last : piece.end]
    return f"<{name}{attributes}>{found.text[first:last]}" + (f"</{name}>" if closing else "")


# ---- adding ----


# Find out how far one level is moved in, in this file.
def _step(found: Pieces) -> str:
    for piece in found.all():
        if piece.parent is not None and "\n" in found.text[piece.parent.start : piece.start]:
            outer, inner = indent_of(found, piece.parent), indent_of(found, piece)
            if inner.startswith(outer) and inner != outer:
                return inner[len(outer) :]
    return "  "


# Say how far a block of code is moved in here. Without an example the habit of the language counts.
def _code_step(found: Pieces, outer: Piece | None) -> str:
    known = _step(found)
    return "    " if language_in(found, outer) in ("python", "c", "cpp", "java", "rust") and not any("\n" in found.text[one.parent.start : one.start] for one in found.all() if one.parent is not None) else known


# Put other words into a text. The marks of long strings become line breaks again.
def _patched(text: str, patches: list[tuple[int, int, str]]) -> str:
    whole, done = "", 0
    for at, end, new in patches:
        whole += text[done:at] + new
        done = end
    return unmarked(whole + text[done:])


# Put units into a piece, or into the file, before the one with this number. A big number means the end.
def inserted(found: Pieces, units: list[Unit], outer: Piece | None, index: int) -> Arranged:
    patches, new = _insertion(found, units, outer, index)
    return _checked(found, new, "any" if holds(found, outer) == "code" else units[0].kind, outer)


# Say what has to be put where, and give the text with it.
def _insertion(found: Pieces, units: list[Unit], outer: Piece | None, index: int) -> tuple[list[tuple[int, int, str]], Arranged]:
    text, kind = found.text, holds(found, outer)
    if kind == "code":
        try:
            patches, start, end = code_patch(found, units[0].words, units[0].kind, outer, index, _code_step(found, outer))
        except NoPlace as reason:
            raise CannotArrange(str(reason)) from None
        return patches, Arranged(_patched(text, patches), start, end)
    units = [_fitting(found, outer, kind, unit) for unit in units]
    beside = content(outer) if outer is not None else found.roots
    index = min(index, len(beside))
    # A remark stays behind the piece it speaks about.
    while 0 < index < len(beside) and remark_of(found, beside[index - 1]) is beside[index]:
        index += 1
    commas = _in_brackets(found, outer)
    block = found.language == "yaml" and not commas
    begin = _bracket(found, outer)[1] + 1 if commas else outer.spans.get("inside", (outer.start, 0))[0] if outer is not None else 0
    # The room before each neighbour tells whether they stand on lines of their own.
    rooms = [text[(beside[number - 1].end if number else begin) : one.start] for number, one in enumerate(beside)]
    if beside:
        lines = "\n" in rooms[min(index, len(beside) - 1)] or (outer is None and index == 0 and "\n" in text.strip()) or (outer is None and len(beside) == 1 and text.endswith("\n"))
        first = next((one for one, room in zip(beside, rooms) if "\n" in room), None)
        if block:
            target = indent_of(found, next((one for one in beside if one.kind in VALUES), beside[0]))
        else:
            target = indent_of(found, first) if first is not None else (indent_of(found, outer) + _step(found) if outer is not None else "")
        lines = lines or (index == len(beside) and beside[-1].kind == "comment" and found.language not in TAGS)
    else:
        lines = units[0].words.startswith("<") if found.language in TAGS else "\n" in text.strip() and found.language == "json"
        target = indent_of(found, outer) + _step(found) if outer is not None else (_step(found) if commas else "")
    in_item = block and outer is not None and outer.kind == "item" and not beside
    if in_item:
        # The first thing in an item stands right behind its sign.
        target = indent_of(found, outer) + "  "
    lines = lines or block or any(unit.remark for unit in units)
    # Words beside words need room between them.
    neighbours = [one for one in beside[max(0, index - 1) : index + 1]]
    wordy = any(one.kind == "text" for one in neighbours) or not units[0].words.startswith("<")
    between = "\n" + target if lines else " " if commas or (wordy and found.language in TAGS) else ""
    more_values = any(one.kind in VALUES for one in beside[index:])
    body = ""
    for number, unit in enumerate(units):
        last = number == len(units) - 1
        comma = "," if commas and unit.kind in VALUES and (more_values or any(one.kind in VALUES for one in units[number + 1 :])) else ""
        body += moved_in(unit.words, "", target) + comma + (f" {unit.remark}" if unit.remark else "") + ("" if last else between)
    patches: list[tuple[int, int, str]] = []
    if commas and not more_values and any(unit.kind in VALUES for unit in units):
        # The value that was the last one needs a comma now, unless it has one.
        before = next((one for one in reversed(beside[:index]) if one.kind in VALUES), None)
        behind = text[before.end :].lstrip()[:1] if before is not None else ","
        if before is not None and behind != ",":
            patches.append((before.end, before.end, ","))
    if index < len(beside):
        place, lead = beside[index].start, ""
        patches.append((place, place, body + between))
    elif beside:
        place, lead = beside[-1].end, between
        patches.append((place, place, lead + body))
    elif in_item or (block and outer is not None):
        place, lead = outer.end, " " if in_item else between
        patches.append((place, place, lead + body))
    elif outer is None and not commas:
        place, lead = 0, ""
        patches.append((0, len(text), body + "\n"))
    else:
        # Room between brackets or tags in which nothing stands.
        end = outer.spans["inside"][1] if found.language in TAGS and outer is not None else text.index("}" if text[begin - 1] == "{" else "]", begin)
        place, lead = begin, between if lines else ""
        patches.append((begin, end, lead + body + ("\n" + (indent_of(found, outer) if outer is not None else "") if lines else "")))
    start = place + sum(len(new) for at, _end, new in patches[:-1]) + len(lead)
    return patches, Arranged(_patched(text, patches), start, start + len(body))


# ---- taking out and moving ----


# Refuse to take the tag around styles and scripts away and leave them in the page.
def _no_torn(found: Pieces, chosen: Collection[Piece]) -> None:
    known = {id(one) for one in chosen}
    for one in found.all() if found.language in TAGS else ():
        if one.parent is not None and id(one.parent) in known and id(one) not in known and language_in(found, one.parent) != language_of_row(found, one.parent):
            raise CannotArrange("CSS and JavaScript cannot stay without the row around them")


# Take pieces out. What is in them and not chosen itself moves out.
def without(found: Pieces, chosen: Collection[Piece]) -> str:
    _no_torn(found, chosen)
    return _checked(found, Arranged(rest_of(found, _with_remarks(found, chosen)), 0, 0)).text


# Move pieces into another one, or to another place in the same, before the one with this number.
def moved(found: Pieces, chosen: Collection[Piece], outer: Piece | None, index: int) -> Arranged:
    _no_torn(found, chosen)
    chosen = _with_remarks(found, chosen)
    if not chosen:
        raise CannotArrange("Nothing is chosen")
    if outer is not None and (outer in chosen or any(one in chosen for one in outer.around())):
        raise CannotArrange("A row cannot move into itself")
    kind, language = holds(found, outer), language_in(found, outer)
    first_ones = [one for one in _tops(found, chosen) if one.kind != "comment"] or _tops(found, chosen)
    if any(language_of_row(found, one) != language for one in first_ones):
        raise CannotArrange("Rows of one language do not fit into another one")
    if kind == "code":
        kinds = {one.kind for one in first_ones}
        if "branch" in kinds and len(kinds) > 1:
            raise CannotArrange("A branch cannot move together with other rows")
        # A definition among them decides about the empty lines.
        named = next((one for one in ("function", "class", "rule", "at-rule") if one in kinds), first_ones[0].kind)
        units = [Unit(named, marked_words_of(found, chosen).rstrip("\n"))]
    else:
        units = [Unit("any", marked_words_of(found, chosen))] if language in TAGS else _units(found, chosen)
    # The new ones are put in first, while all places are still known. Then the old ones go.
    patches, new = _insertion(found, units, outer, index)
    both = pieces_of(found.path, new.text)

    # Say where something is after putting in.
    def now(place: int) -> int:
        return place + sum(len(words) - (end - at) for at, end, words in patches if at <= place)

    old_places = {(now(one.start), one.kind) for one in chosen if one.kind != "attribute"}
    old = {one for one in both.all() if (one.start, one.kind) in old_places}
    if len(old) != len(old_places):
        raise CannotArrange("That does not fit there")
    # Their attributes go with them.
    old |= {one for piece in old for one in piece.children if one.kind == "attribute"}
    text = rest_of(both, old)
    tops = _tops(both, old)
    if all(one.end <= new.start for one in tops):
        start = len(text) - (len(new.text) - new.start)
    elif all(one.start >= new.end for one in tops):
        start = new.start
    else:
        # Count the pieces that stay before it.
        number = sum(1 for one in both.all() if one.start < new.start and one not in old and one.kind != "attribute")
        start = next((one.start for count, one in enumerate(one for one in pieces_of(found.path, text).all() if one.kind != "attribute") if count == number), new.start)
    kind = "any" if kind == "code" else _fitting(found, outer, kind, units[0]).kind
    return _checked(found, Arranged(text, start, start + new.end - new.start), kind, outer)
