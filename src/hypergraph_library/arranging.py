# Changes the pieces of HTML, YAML and JSON files: other words, new pieces, taking out, moving.
# Everything here gives a new text. Whoever asked decides what happens with it.

from __future__ import annotations

import json
import re
from collections.abc import Collection
from dataclasses import dataclass, replace

from hypergraph_library.choosing import VALUES, content, indent_of, moved_in, rest_of, words_of
from hypergraph_library.languages import VOID
from hypergraph_library.pieces import Piece, Pieces, pieces_of

# What stands in a page itself, and not in its styles and scripts.
_OF_PAGES = ("element", "text", "comment", "doctype", "attribute")

# A tag at the beginning of some words: its name, its attributes, and what follows.
_TAG = re.compile(r"""<([A-Za-z][\w:.-]*)((?:"[^"]*"|'[^']*'|[^"'>])*)>(.*)$""", re.DOTALL)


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


# Say whether a piece of a page belongs to its styles or scripts.
def _foreign(found: Pieces, piece: Piece) -> bool:
    outer = piece.parent
    if found.language != "html":
        return False
    return piece.kind not in _OF_PAGES or (outer is not None and (outer.kind != "element" or _name(found, outer).lower() in ("style", "script")))


# Refuse what is written in another language than the file.
def _no_foreign(found: Pieces, piece: Piece) -> None:
    if _foreign(found, piece):
        raise CannotArrange("Rows of CSS and JavaScript cannot be changed in the list yet. The button Text leads to the words.")


# Give the sign with which a value begins that holds others in brackets, or nothing.
def _bracket(found: Pieces, outer: Piece | None) -> tuple[str, int]:
    if outer is not None:
        place = outer.spans.get("value", (outer.end, outer.end))[0]
    else:
        place = min((place for sign in "{[" if (place := found.text.find(sign)) >= 0), default=len(found.text))
    sign = found.text[place : place + 1]
    return (sign, place) if sign in ("{", "[") and (outer is not None or found.language == "json") else ("", place)


# Say what a piece can hold: "pair", "item", "any", or "either" when nothing decides it yet. No piece means the file.
def holds(found: Pieces, outer: Piece | None) -> str:
    if found.language == "html":
        if outer is None:
            return "any"
        _no_foreign(found, outer)
        name = _name(found, outer)
        if name.lower() in ("style", "script"):
            raise CannotArrange("CSS and JavaScript cannot be changed in the list yet. The button Text leads to the words.")
        if outer.kind != "element" or name.lower() in VOID or "inside" not in outer.spans:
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
    return found.language != "html" and bool(_bracket(found, outer)[0])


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
def _closed(words: str) -> str:
    if words.startswith("<!--"):
        return words if words.endswith("-->") else words + " -->"
    if not words.startswith("<") or words.startswith("<!"):
        return words
    name, attributes, behind = _tag(words)
    whole = f"<{name}{attributes}>{behind}"
    if name.lower() in VOID or attributes.endswith("/") or re.search(rf"</{re.escape(name)}\s*>\s*$", behind, re.IGNORECASE):
        return whole
    return f"{whole}</{name}>"


# Turn typed words into something that fits into a piece, or into the file.
def typed(found: Pieces, outer: Piece | None, words: str) -> Unit:
    kind, words = holds(found, outer), words.strip()
    if not words:
        raise CannotArrange("Nothing was typed")
    if kind == "any":
        return Unit("any", _closed(words))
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


# Find the comment that stands behind a piece in the same line.
def _remark(found: Pieces, piece: Piece) -> Piece | None:
    beside = piece.parent.children if piece.parent is not None else found.roots
    behind = next((one for one in beside if one.start >= piece.end), None)
    if found.language == "html" or behind is None or behind.kind != "comment" or "\n" in found.text[piece.end : behind.start]:
        return None
    return behind


# List the chosen pieces that lie in no other chosen one.
def _tops(found: Pieces, chosen: Collection[Piece]) -> list[Piece]:
    known = {id(one) for one in chosen}
    return [one for one in found.all() if id(one) in known and not any(id(outer) in known for outer in one.around())]


# Add the remarks of chosen rows, because they speak about them.
def _with_remarks(found: Pieces, chosen: Collection[Piece]) -> set[Piece]:
    return {*chosen, *(remark for one in _tops(found, chosen) if (remark := _remark(found, one)) is not None)}


# Copy the chosen pieces one by one, each with its remark.
def _units(found: Pieces, chosen: set[Piece]) -> list[Unit]:
    units, told = [], set()
    for top in _tops(found, chosen):
        if top in told:
            continue
        inside = {one for one in chosen if one is top or top in one.around()}
        remark = _remark(found, top)
        remark = remark if remark in chosen else None
        told.add(remark)
        units.append(Unit(top.kind, words_of(found, inside).rstrip("\n"), found.text_of(remark) if remark is not None else ""))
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
    if kind:
        piece = next((one for one in found.all() if one.start >= new.start and one.kind != "attribute"), None)
        if piece is None or piece.start != new.start or (kind != "any" and piece.kind != kind):
            raise CannotArrange("That would mean something else than this row")
        # Some elements end by themselves when another one begins.
        around = [piece.parent.kind, piece.parent.name] if piece.parent is not None else None
        if around != ([outer.kind, outer.name] if outer is not None else None):
            raise CannotArrange("That does not fit there: it would land in another row")
    return new


# ---- changing ----


# Say whether an element holds nothing but words in one line, so that its row offers all of it.
def _is_leaf(found: Pieces, piece: Piece) -> bool:
    inside, (first, last) = content(piece), piece.spans.get("inside", (0, 0))
    if inside:
        return len(inside) == 1 and inside[0].kind == "text" and "\n" not in found.text_of(inside[0])
    return not found.text[first:last].strip()


# Give the words of a row as they are typed: only its own part when it holds other rows.
def own_words(found: Pieces, piece: Piece) -> str:
    _no_foreign(found, piece)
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
    own_words(found, piece)
    words = words.strip()
    if not words:
        raise CannotArrange("Nothing was typed. The key Delete takes a row out.")
    start, end, kind = piece.start, piece.end, piece.kind
    if piece.kind == "element":
        words, kind = _new_element(found, piece, words), "any"
    elif found.language == "html":
        words, kind = _closed(words), "any"
    elif piece.kind in VALUES and content(piece):
        first, last = piece.spans["name"]
        name = json.dumps(words.strip('"'), ensure_ascii=False) if found.language == "json" else words.rstrip(":").rstrip()
        words = found.text[start:first] + name + found.text[last:end]
    elif piece.kind in VALUES:
        words = typed(found, piece.parent, words).words
    return _checked(found, Arranged(found.text[:start] + words + found.text[end:], start, start + len(words)), kind, piece.parent)


# Write an element with another tag around what is in it.
def _new_element(found: Pieces, piece: Piece, words: str) -> str:
    name, attributes, behind = _tag(words)
    inside, (first, last) = content(piece), piece.spans.get("inside", (piece.end, piece.end))
    if _is_leaf(found, piece):
        if behind or inside:
            # Room behind the words stays.
            room = found.text[inside[0].end : last] if inside else ""
            closed = _closed(f"<{name}{attributes}>{behind}")
            ending = f"</{name}>"
            return closed.removesuffix(ending) + room + ending if closed.endswith(ending) else closed
        blank = found.text[first:last]
        return _closed(words).replace(f"></{name}>", f">{blank}</{name}>") if blank else _closed(words)
    if behind.strip():
        raise CannotArrange("Words for an element that holds rows get a row of their own")
    if name.lower() in VOID:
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


# Put units into a piece, or into the file, before the one with this number. A big number means the end.
def inserted(found: Pieces, units: list[Unit], outer: Piece | None, index: int) -> Arranged:
    patches, new = _insertion(found, units, outer, index)
    return _checked(found, new, units[0].kind, outer)


# Say what has to be put where, and give the text with it.
def _insertion(found: Pieces, units: list[Unit], outer: Piece | None, index: int) -> tuple[list[tuple[int, int, str]], Arranged]:
    text, kind = found.text, holds(found, outer)
    units = [_fitting(found, outer, kind, unit) for unit in units]
    beside = content(outer) if outer is not None else found.roots
    index = min(index, len(beside))
    # A remark stays behind the piece it speaks about.
    while 0 < index < len(beside) and _remark(found, beside[index - 1]) is beside[index]:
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
        lines = lines or (index == len(beside) and beside[-1].kind == "comment" and found.language != "html")
    else:
        lines = units[0].words.startswith("<") if found.language == "html" else "\n" in text.strip() and found.language == "json"
        target = indent_of(found, outer) + _step(found) if outer is not None else (_step(found) if commas else "")
    in_item = block and outer is not None and outer.kind == "item" and not beside
    if in_item:
        # The first thing in an item stands right behind its sign.
        target = indent_of(found, outer) + "  "
    lines = lines or block or any(unit.remark for unit in units)
    # Words beside words need room between them.
    neighbours = [one for one in beside[max(0, index - 1) : index + 1]]
    wordy = any(one.kind == "text" for one in neighbours) or not units[0].words.startswith("<")
    between = "\n" + target if lines else " " if commas or (wordy and found.language == "html") else ""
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
        end = outer.spans["inside"][1] if found.language == "html" and outer is not None else text.index("}" if text[begin - 1] == "{" else "]", begin)
        place, lead = begin, between if lines else ""
        patches.append((begin, end, lead + body + ("\n" + (indent_of(found, outer) if outer is not None else "") if lines else "")))
    start = place + sum(len(new) for at, _end, new in patches[:-1]) + len(lead)
    whole, done = "", 0
    for at, end, new in patches:
        whole += text[done:at] + new
        done = end
    return patches, Arranged(whole + text[done:], start, start + len(body))


# ---- taking out and moving ----


# Refuse to tear styles and scripts apart.
def _no_torn(found: Pieces, chosen: Collection[Piece]) -> None:
    known = {id(one) for one in chosen}
    for one in found.all():
        if (id(one) in known) != (one.parent is not None and id(one.parent) in known):
            _no_foreign(found, one)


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
    holds(found, outer)
    units = [Unit("any", words_of(found, chosen))] if found.language == "html" else _units(found, chosen)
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
    kind = _fitting(found, outer, holds(found, outer), units[0]).kind
    return _checked(found, Arranged(text, start, start + new.end - new.start), kind, outer)
