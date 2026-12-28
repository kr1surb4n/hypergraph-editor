# Reads the words and tables of office documents into pages. They are archives of XML; macros in them are not looked at.

from __future__ import annotations

import datetime
import math
import posixpath
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator
from xml.etree import ElementTree

from workspace_shell_dpg.page import Grid, Page, Row, Span, say

# So many rows and columns are shown, and one part of a document may be so big when it is unpacked.
MOST_ROWS, MOST_COLUMNS = 400, 60
MOST_BYTES = 40_000_000

# How big the letters of a heading are, by its level.
SIZES = (1.7, 1.45, 1.25, 1.1)
STEP = 16.0

WORDS = (".docx", ".docm", ".dotx", ".odt", ".ott")
SHEETS = (".xlsx", ".xlsm", ".xltx", ".ods", ".ots")
SLIDES = (".pptx", ".pptm", ".potx", ".ppsx", ".odp", ".otp")
OLD = (".doc", ".xls", ".ppt")
OFFICE = (*WORDS, *SHEETS, *SLIDES, *OLD)

# The first bytes of the old formats, and of new ones that are locked with a password.
_OLD_MARK = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"

Element = ElementTree.Element


class NotADocument(ValueError):
    # Says that a file is not what its ending promises.
    pass


# Give the name of an element or an attribute without the address of its vocabulary.
def _local(name: str) -> str:
    return name.rpartition("}")[2]


# Give an attribute, whatever vocabulary it belongs to.
def _attribute(element: Element, name: str, default: str = "") -> str:
    return next((value for key, value in element.attrib.items() if _local(key) == name), default)


# Find the first child with a name.
def _child(element: Element | None, name: str) -> Element | None:
    return next((one for one in element if _local(one.tag) == name), None) if element is not None else None


# Find everything with a name, however deep it lies.
def _all(element: Element, name: str) -> Iterator[Element]:
    return (one for one in element.iter() if _local(one.tag) == name)


# Read a number of steps or repeats, and do not believe what makes no sense.
def _count(text: str, most: int, default: int = 1) -> int:
    return max(0, min(most, int(text))) if text.isascii() and text.isdigit() and len(text) < 10 else default


# Open one part of an archive, unless it is too big.
def _open(archive: zipfile.ZipFile, name: str):
    if archive.getinfo(name).file_size > MOST_BYTES:
        raise NotADocument("This document is too big to be shown")
    return archive.open(name)


# Read one part of an archive as XML.
def _tree(archive: zipfile.ZipFile, name: str) -> Element:
    with _open(archive, name) as source:
        return ElementTree.parse(source).getroot()


# Read where the relations of a part lead, by their ids.
def _targets(archive: zipfile.ZipFile, part: str) -> dict[str, str]:
    folder, name = posixpath.split(part)
    found = {}
    for one in _tree(archive, f"{folder}/_rels/{name}.rels"):
        target = one.get("Target", "")
        # A target that begins with a stroke counts from the top of the archive.
        found[one.get("Id", "")] = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join(folder, target))
    return found


# Read an office document. Raises an error when it is none.
def read_document(path: Path, part: int) -> Page:
    with open(path, "rb") as source:
        if source.read(8) == _OLD_MARK:
            return Page((say("This document has an old format or a password, so it cannot be shown."), say("LibreOffice can save it as docx, xlsx or pptx.")))
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
            for main, read in _READERS.items():
                if main in names:
                    return read(archive, part)
    except (zipfile.BadZipFile, ElementTree.ParseError, KeyError, RuntimeError, NotImplementedError, OverflowError, LookupError) as error:
        raise NotADocument(str(error)) from error
    raise NotADocument("There is no document in it")


# ---- words ----


@dataclass
class _Writer:
    # Collects the rows of a text.
    rows: list = field(default_factory=list)

    # Say whether there is room for more.
    @property
    def full(self) -> bool:
        return len(self.rows) >= MOST_ROWS

    # Add a paragraph. A level makes it a heading, and a depth makes it an entry of a list.
    def add(self, spans: list[Span], level: int = 0, depth: int = 0) -> None:
        spans = [span for span in spans if span.text]
        if level:
            size = SIZES[min(level, len(SIZES)) - 1]
            self.rows.append(Row(tuple(Span(span.text, "heading", "bold") for span in spans), size, above=8.0))
        elif depth:
            self.rows.append(Row((Span("• "), *spans), indent=STEP * min(depth, 12) - 8.0, hang=12.0))
        else:
            self.rows.append(Row(tuple(spans), above=3.0))

    # Add a table.
    def add_table(self, rows: list[list[str]]) -> None:
        rows = [row[:MOST_COLUMNS] for row in rows[:MOST_ROWS] if row]
        if rows:
            wide = max(len(row) for row in rows)
            self.rows.append(Grid(tuple(tuple(row + [""] * (wide - len(row))) for row in rows), header=False, above=6.0))

    # Give the page.
    def page(self) -> Page:
        if not self.rows:
            return Page((say("This document has no words"),))
        return Page((*self.rows, say("… goes on", above=4.0)) if self.full else tuple(self.rows))


# Say whether a mark such as bold is set. Without a value it is.
def _is_on(marks: Element | None, name: str) -> bool:
    mark = _child(marks, name)
    return mark is not None and _attribute(mark, "val", "1") not in ("0", "false", "off", "none")


# Collect the words of a paragraph of Word. What was deleted under supervision is left out.
def _word_spans(paragraph: Element) -> list[Span]:
    spans = []
    for one in paragraph:
        kind = _local(one.tag)
        if kind == "r":
            marks = _child(one, "rPr")
            font = "bold" if _is_on(marks, "b") else "soft" if _is_on(marks, "i") else "plain"
            words = ""
            for piece in one:
                name = _local(piece.tag)
                words += (piece.text or "") if name == "t" else " " if name in ("tab", "br", "cr") else ""
            spans.append(Span(words, "text", font))
        elif kind in ("hyperlink", "ins", "smartTag", "sdt", "sdtContent", "fldSimple"):
            spans += _word_spans(one)
    return spans


# Read a document of Word.
def _read_word(archive: zipfile.ZipFile, _part: int) -> Page:
    levels: dict[str, int] = {}
    if "word/styles.xml" in archive.namelist():
        for style in _all(_tree(archive, "word/styles.xml"), "style"):
            name = _child(style, "name")
            # The id of a style is translated, but the name behind it is always English.
            heading = re.fullmatch(r"(?:heading (\d)|(title))", _attribute(name, "val").lower()) if name is not None else None
            if heading:
                levels[_attribute(style, "styleId")] = int(heading[1] or 1)
    writer = _Writer()

    # Go through paragraphs and tables, also those inside other frames.
    def read(around: Element) -> None:
        for one in around:
            kind = _local(one.tag)
            if writer.full:
                return
            if kind == "p":
                marks = _child(one, "pPr")
                style, listed = _child(marks, "pStyle"), _child(marks, "numPr")
                deep = _child(listed, "ilvl")
                depth = 0 if listed is None else 1 + (_count(_attribute(deep, "val"), 12, 0) if deep is not None else 0)
                writer.add(_word_spans(one), levels.get(_attribute(style, "val"), 0) if style is not None else 0, depth)
            elif kind == "tbl":
                rows = [
                    [" ".join("".join(span.text for span in _word_spans(words)) for words in _all(cell, "p")) for cell in row if _local(cell.tag) == "tc"]
                    for row in one
                    if _local(row.tag) == "tr"
                ]
                writer.add_table(rows)
            elif kind in ("sdt", "sdtContent", "ins"):
                read(one)

    body = _child(_tree(archive, "word/document.xml"), "body")
    if body is None:
        raise NotADocument("There is no text in it")
    read(body)
    return writer.page()


# ---- the open formats ----


# Read which styles of an open document are bold or slanted.
def _open_fonts(root: Element) -> dict[str, str]:
    fonts = {}
    for style in _all(root, "style"):
        marks = _child(style, "text-properties")
        if marks is not None:
            fonts[_attribute(style, "name")] = "bold" if _attribute(marks, "font-weight") == "bold" else "soft" if _attribute(marks, "font-style") == "italic" else "plain"
    return fonts


# Collect the words of a paragraph of an open document.
def _open_spans(element: Element, fonts: dict[str, str], font: str = "plain") -> list[Span]:
    spans = [Span(element.text or "", "text", font)]
    for one in element:
        kind = _local(one.tag)
        if kind == "s":
            spans.append(Span(" " * _count(_attribute(one, "c"), 200), "text", font))
        elif kind in ("tab", "line-break"):
            spans.append(Span(" ", "text", font))
        elif kind not in ("annotation", "note", "frame", "tracked-changes"):
            inner = fonts.get(_attribute(one, "style-name"), "plain")
            spans += _open_spans(one, fonts, inner if inner != "plain" else font)
        spans.append(Span(one.tail or "", "text", font))
    return [span for span in spans if span.text]


# Collect the words of everything in an element, paragraph by paragraph.
def _open_words(element: Element) -> str:
    return " ".join("".join(span.text for span in _open_spans(one, {})) for one in _all(element, "p"))


# Read the cells of a table of an open document. One record can stand for many equal rows or cells.
def _open_cells(table: Element) -> list[list[str]]:
    rows: list[list[str]] = []
    for row in _all(table, "table-row"):
        cells: list[str] = []
        for cell in row:
            if _local(cell.tag) in ("table-cell", "covered-table-cell"):
                cells += [_open_words(cell)] * _count(_attribute(cell, "number-columns-repeated"), MOST_COLUMNS - len(cells))
        while cells and not cells[-1]:
            cells.pop()
        rows += [list(cells) for _one in range(_count(_attribute(row, "number-rows-repeated"), MOST_ROWS - len(rows)))]
        if len(rows) >= MOST_ROWS:
            break
    while rows and not rows[-1]:
        rows.pop()
    return rows


# Read a document of Writer, Calc or Impress.
def _read_open(archive: zipfile.ZipFile, part: int) -> Page:
    root = _tree(archive, "content.xml")
    fonts, body = _open_fonts(root), _child(root, "body")
    text, sheets, talk = (_child(body, name) for name in ("text", "spreadsheet", "presentation"))
    if sheets is not None:
        tables = [one for one in sheets if _local(one.tag) == "table"]
        return _sheet_page([_attribute(one, "name") for one in tables], part, lambda place: _open_cells(tables[place]))
    if talk is not None:
        slides = [one for one in talk if _local(one.tag) == "page"]

        # Give the title and the words of a slide.
        def words(place: int) -> tuple[list[str], list[str]]:
            titles, others = [], []
            for frame in _all(slides[place], "frame"):
                into = titles if _attribute(frame, "class") == "title" else others
                into += ["".join(span.text for span in _open_spans(one, {})) for one in _all(frame, "p")]
            return titles, others

        return _slide_page(len(slides), part, words)
    if text is None:
        raise NotADocument("There is no text in it")
    writer = _Writer()

    # Go through headings, paragraphs, lists and tables.
    def read(around: Element, depth: int) -> None:
        for one in around:
            kind = _local(one.tag)
            if writer.full:
                return
            if kind in ("h", "p"):
                writer.add(_open_spans(one, fonts), _count(_attribute(one, "outline-level"), 9) if kind == "h" else 0, depth)
            elif kind == "table":
                writer.add_table(_open_cells(one))
            elif kind in ("list", "list-item", "section", "list-header", "index-body", "table-of-content"):
                read(one, depth + (kind == "list"))

    read(text, 0)
    return writer.page()


# ---- sheets ----


# Give the letters of a column: A, B, … Z, AA, AB.
def _letters(number: int) -> str:
    name = ""
    while number >= 0:
        name, number = chr(65 + number % 26) + name, number // 26 - 1
    return name


# Show one sheet with the letters of its columns and the numbers of its rows.
def _sheet_page(names: list[str], part: int, cells_of) -> Page:
    if not names:
        raise NotADocument("There are no sheets in it")
    part = max(1, min(part, len(names)))
    cells = cells_of(part - 1)
    title = say(f"Sheet {part} of {len(names)} · {names[part - 1]}")
    if not any(cells):
        blocks: tuple = (title, say("This sheet is empty"))
    else:
        wide = max(len(row) for row in cells)
        rows = [("", *(_letters(number) for number in range(wide)))]
        rows += [(str(number), *(" ".join(cell.split()) for cell in row), *([""] * (wide - len(row)))) for number, row in enumerate(cells, 1) if row]
        blocks = (title, Grid(tuple(rows), above=4.0))
        if len(cells) >= MOST_ROWS:
            blocks += (say("… goes on"),)
    return Page(blocks, part=part, parts=len(names), part_name="sheet")


# The numbers under which Excel keeps its own ways to write dates and times.
_DATES = {*range(14, 23), *range(27, 37), 45, 46, 47, *range(50, 59)}


# Read which styles of a workbook are dates.
def _date_styles(archive: zipfile.ZipFile) -> set[int]:
    if "xl/styles.xml" not in archive.namelist():
        return set()
    root = _tree(archive, "xl/styles.xml")
    dates = set(_DATES)
    for one in _all(root, "numFmt"):
        # Words in quotes and colours in brackets are no signs of a date.
        code = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", _attribute(one, "formatCode")).lower()
        if re.search(r"[ymdhs]", code) and "general" not in code:
            dates.add(_count(_attribute(one, "numFmtId"), 10**9, -1))
    styles = _child(root, "cellXfs")
    return {place for place, one in enumerate(styles if styles is not None else ()) if _count(_attribute(one, "numFmtId"), 10**9, -1) in dates}


# Write a number of Excel as people do. Its dates are days since the end of 1899.
def _number(text: str, is_date: bool) -> str:
    try:
        value = float(text)
        if not math.isfinite(value):
            return text
        if is_date and 0 <= value < 2_958_466:
            moment = datetime.datetime(1899, 12, 30) + datetime.timedelta(seconds=round(value * 86400))
            if value < 1:
                return f"{moment:%H:%M}"
            return f"{moment:%Y-%m-%d}" if value == int(value) else f"{moment:%Y-%m-%d %H:%M}"
        return f"{value:.15g}" if abs(value) < 1e15 else text
    except (ValueError, OverflowError):
        return text


# Give the place of a cell from a name such as AB12, counted from 0.
def _column(name: str, default: int) -> int:
    number = 0
    for letter in name[:3]:
        if not "A" <= letter <= "Z":
            break
        number = number * 26 + ord(letter) - 64
    return number - 1 if number else default


# Read the rows of a sheet of Excel, as far as they are shown.
def _excel_cells(archive: zipfile.ZipFile, name: str) -> list[list[str]]:
    dates = _date_styles(archive)
    rows: list[list[str]] = []
    # Words that many cells share are kept elsewhere; note which ones are needed.
    shared: dict[int, list[tuple[int, int]]] = {}
    with _open(archive, name) as source:
        for _event, row in ElementTree.iterparse(source):
            if _local(row.tag) != "row":
                continue
            place = _count(_attribute(row, "r"), 10**8, len(rows) + 1) - 1
            if place >= MOST_ROWS:
                rows += [[] for _one in range(MOST_ROWS - len(rows))]
                break
            rows += [[] for _one in range(place + 1 - len(rows))]
            cells: list[str] = []
            for cell in row:
                column = _column(_attribute(cell, "r"), len(cells))
                if column >= MOST_COLUMNS:
                    break
                kind, value = _attribute(cell, "t", "n"), _child(cell, "v")
                text = (value.text or "") if value is not None else ""
                cells += [""] * (column + 1 - len(cells))
                if kind == "s" and text:
                    shared.setdefault(_count(text, 10**9, -1), []).append((place, column))
                elif kind == "inlineStr":
                    cells[column] = "".join(one.text or "" for one in _all(cell, "t"))
                elif kind == "b":
                    cells[column] = "yes" if text == "1" else "no"
                elif kind == "n" and text:
                    cells[column] = _number(text, _count(_attribute(cell, "s"), 10**9, -1) in dates)
                else:
                    cells[column] = text
            rows[place] = cells
            # A big sheet must not stay in the memory as a whole.
            row.clear()
    if shared:
        with _open(archive, "xl/sharedStrings.xml") as source:
            number, last = 0, max(shared)
            for _event, one in ElementTree.iterparse(source):
                if _local(one.tag) != "si":
                    continue
                if number in shared:
                    # Hints for reading Japanese are no part of the words.
                    hints = {id(hint) for sound in _all(one, "rPh") for hint in sound.iter()}
                    words = "".join(piece.text or "" for piece in _all(one, "t") if id(piece) not in hints)
                    for place, column in shared[number]:
                        rows[place][column] = words
                one.clear()
                number += 1
                if number > last:
                    break
    return rows


# Read a workbook of Excel.
def _read_excel(archive: zipfile.ZipFile, part: int) -> Page:
    targets = _targets(archive, "xl/workbook.xml")
    sheets = [one for one in _all(_tree(archive, "xl/workbook.xml"), "sheet")]
    # A sheet may be only a chart, which has no cells.
    places = [targets.get(_attribute(one, "id"), "") for one in sheets]
    names = [_attribute(one, "name") for one in sheets]
    return _sheet_page(names, part, lambda place: _excel_cells(archive, places[place]) if "chartsheets" not in places[place] else [])


# ---- slides ----


# Show the words of one slide, its title first.
def _slide_page(count: int, part: int, words_of) -> Page:
    if not count:
        raise NotADocument("There are no slides in it")
    part = max(1, min(part, count))
    titles, others = words_of(part - 1)
    writer = _Writer()
    for words in titles:
        if words.strip():
            writer.add([Span(words)], level=1)
    for words in others:
        if words.strip() and not writer.full:
            writer.add([Span(words)], depth=1)
    rows = writer.rows or [say("This slide has no words")]
    return Page((say(f"Slide {part} of {count}"), *rows), part=part, parts=count, part_name="slide")


# Read a talk of PowerPoint.
def _read_talk(archive: zipfile.ZipFile, part: int) -> Page:
    targets = _targets(archive, "ppt/presentation.xml")
    order = [targets[_attribute_of_relation(one)] for one in _all(_tree(archive, "ppt/presentation.xml"), "sldId")]

    # Give the title and the words of a slide.
    def words(place: int) -> tuple[list[str], list[str]]:
        titles, others = [], []
        root = _tree(archive, order[place])
        for shape in root.iter():
            if _local(shape.tag) not in ("sp", "graphicFrame"):
                continue
            kinds = {_attribute(one, "type") for one in _all(shape, "ph")}
            into = titles if kinds & {"title", "ctrTitle"} else others
            into += ["".join(" " if _local(one.tag) == "br" else one.text or "" for one in words.iter() if _local(one.tag) in ("t", "br")) for words in _all(shape, "p")]
        return titles, others

    return _slide_page(len(order), part, words)


# Give the id of the relation that a slide has. It also has an id of its own, without a vocabulary.
def _attribute_of_relation(element: Element) -> str:
    return next((value for key, value in element.attrib.items() if key.endswith("}id")), "")


# The part by which each kind of document is known.
_READERS = {
    "word/document.xml": _read_word,
    "xl/workbook.xml": _read_excel,
    "ppt/presentation.xml": _read_talk,
    "content.xml": _read_open,
}
