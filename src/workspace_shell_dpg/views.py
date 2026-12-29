# Finds out what a file is and reads its beginning into a page. Files are only data here: nothing is run or unpacked to the disk.

from __future__ import annotations

import bz2
import codecs
import csv
import gzip
import io
import lzma
import mimetypes
import re
import stat
import tarfile
import time
import zipfile
import zlib
from pathlib import Path
from typing import Any, BinaryIO, Iterable

from workspace_shell_dpg import web_pages
from workspace_shell_dpg.image_preview import FONT_EXTENSIONS, IMAGE_EXTENSIONS
from workspace_shell_dpg.code_colours import lexer_for, style_of
from workspace_shell_dpg.databases import MARK, read_database, read_portion
from workspace_shell_dpg.documents import OFFICE, NotADocument, read_document
from workspace_shell_dpg.markdown import read_markdown
from workspace_shell_dpg.media import MEDIA, PDF, NotDone, read_media, read_pdf
from workspace_shell_dpg.page import Dump, Grid, Page, Row, Span, say

# So much of a text is read, so many of its lines are shown, and so many names of an archive.
MOST_BYTES = 16384
MOST_LINES = 400
MOST_NAMES = 300
# The same for a card that scrolls. Bigger texts than that are not coloured, because it would take too long.
MOST_SCROLLED_BYTES, MOST_SCROLLED_LINES, MOST_SCROLLED_ROWS, MOST_COLOURED = 2_000_000, 20_000, 5_000, 400_000

# Reading an archive may take so long, in seconds.
ARCHIVE_TIME = 0.25

# The look of an HTML file as a browser shows it.
RENDERED = "rendered"
# A portion of the rows of a long table: this, the number of the table and that of the portion.
ROWS = "rows "

GOES_ON = "… goes on"

MARKDOWN = (".md", ".markdown", ".mdown", ".mkd")
TABLES = (".csv", ".tsv")
# Files whose preview is not their text, so that the text is worth a look of its own.
WITH_SOURCE = (*MARKDOWN, *TABLES, ".svg")

_TAR = re.compile(r"\.(tar(\.(gz|bz2|xz))?|tgz|tbz2?|txz)$")
_PACKED = {".gz": gzip.open, ".bz2": bz2.open, ".xz": lzma.open}
# What reading damaged or unusual files can end with.
_TROUBLE = (OSError, ValueError, EOFError, RuntimeError, NotImplementedError, zipfile.BadZipFile, tarfile.TarError, lzma.LZMAError, zlib.error, csv.Error)
_UNSEEN = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u200e\u200f\u202a-\u202e\u2066-\u2069]")


# Write a number of bytes as people say it.
def _amount(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    number = float(size)
    for unit in ("KB", "MB", "GB", "TB"):
        number /= 1024
        if number < 1024 or unit == "TB":
            break
    return f"{number:.1f} {unit}"


# ---- text ----


# Turn the first bytes of a file into text: the words, and whether they are not UTF-8. None when it is no text.
def decode_start(data: bytes, more: bool) -> tuple[str, bool] | None:
    for mark, name in ((codecs.BOM_UTF8, "utf-8"), (codecs.BOM_UTF16_LE, "utf-16-le"), (codecs.BOM_UTF16_BE, "utf-16-be")):
        if data.startswith(mark):
            return codecs.getincrementaldecoder(name)("replace").decode(data[len(mark) :], final=not more), False
    if b"\0" in data:
        return None
    try:
        # The last letter may be cut in the middle, and that is no fault.
        text, foreign = codecs.getincrementaldecoder("utf-8")().decode(data, final=not more), False
    except UnicodeDecodeError:
        text, foreign = data.decode("cp1252", errors="replace"), True
    # Text has hardly any signs that nobody can see, and mostly ordinary letters.
    odd = sum(one < 32 and one not in b"\t\n\r\f\x1b" for one in data)
    strange = sum(one > 127 for one in data) if foreign else 0
    return None if odd * 50 > len(data) or strange * 3 > len(data) else (text, foreign)


# Take out what cannot be shown, and use one kind of line break.
def _clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return _UNSEEN.sub("", re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text))


# Colour code and give its lines.
def _colour(text: str, lexer: Any) -> list[tuple[Span, ...]]:
    lines: list[list[Span]] = [[]]
    text = text.expandtabs(4)
    try:
        tokens: Iterable = lexer.get_tokens(text) if lexer is not None else [("", text)]
        for kind, words in tokens:
            first, *others = words.split("\n")
            style = style_of(kind)
            if first:
                lines[-1].append(Span(first, style, "mono"))
            for one in others:
                lines.append([Span(one, style, "mono")] if one else [])
    except Exception:  # noqa: BLE001 - a fault in one of 500 languages must not hide the text
        return [(Span(line, "text", "mono"),) for line in text.split("\n")]
    return [tuple(line) for line in lines]


# Colour a piece of code inside another text by the name of its language.
def _colour_named(text: str, language: str) -> list[tuple[Span, ...]]:
    return _colour(text, lexer_for(f"={language}", text) if language else None)


# Find out which sign stands between the columns: the one that gives most rows the same number of cells.
def _between_columns(name: str, lines: list[str]) -> str:
    if name.endswith(".tsv"):
        return "\t"
    best, most = ",", 0
    for sign in ",;\t|":
        counts = [len(row) for row in csv.reader(lines[:20], delimiter=sign) if row]
        usual = max(set(counts), key=counts.count) if counts else 0
        fitting = counts.count(usual) * usual if usual > 1 else 0
        if fitting > most:
            best, most = sign, fitting
    return best


# Read a table.
def _table(name: str, text: str, most: int = MOST_LINES) -> Grid | None:
    lines = text.splitlines(keepends=True)
    rows = [[" ".join(cell.split()) for cell in row] for row in csv.reader(lines, delimiter=_between_columns(name, lines)) if row]
    rows = rows[:most]
    if not rows:
        return None
    count = max(len(row) for row in rows)
    return Grid(tuple(tuple(row + [""] * (count - len(row))) for row in rows))


# Read a text in the way that fits its name.
def _text_page(name: str, text: str, more: bool, look: str, whole: bool = False) -> list:
    text = _clean(text)
    if more and "\n" in text:
        # The last line is cut anywhere, so it could be misunderstood.
        text = text.rpartition("\n")[0]
    text = text.rstrip("\n")
    lines = text.split("\n")
    is_table = look == "preview" and name.endswith(TABLES)
    most = (MOST_SCROLLED_ROWS if is_table else MOST_SCROLLED_LINES) if whole else MOST_LINES
    if len(lines) > most:
        text, more = "\n".join(lines[:most]), True
    blocks: list = []
    if look == "preview" and name.endswith(MARKDOWN):
        blocks = read_markdown(text, _colour_named)
    elif is_table:
        try:
            table = _table(name, text, most)
            blocks = [table] if table is not None else []
        except csv.Error:
            blocks = []
    if not blocks:
        lexer = lexer_for(name, text) if len(text) <= MOST_COLOURED else None
        if lexer is not None:
            blocks = [Row(spans) for spans in _colour(text, lexer)]
        else:
            # A table as text still wants letters of equal width.
            font = "mono" if name.endswith(TABLES) else "plain"
            blocks = [Row((Span(line, "text", font),)) for line in text.expandtabs(4).split("\n")]
    return [*blocks, say(GOES_ON, above=4.0)] if more else blocks


# ---- archives ----


class _InTime:
    # Reads on until the time is up, so that a huge archive cannot hold up the window.
    def __init__(self, source: BinaryIO, until: float):
        self._source = source
        self._until = until

    # Read some bytes, or stop.
    def read(self, size: int = -1) -> bytes:
        if time.monotonic() > self._until:
            raise TimeoutError
        return self._source.read(size)


# List what is in an archive: names with sizes, and whether there is more. None when it is none.
def _names_in(path: Path, name: str) -> tuple[list[tuple[str, int]], bool] | None:
    found: list[tuple[str, int]] = []
    until = time.monotonic() + ARCHIVE_TIME
    if _TAR.search(name):
        packed = next((way for end, way in ((("gz", "tgz"), gzip.open), (("bz2", "tbz", "tbz2"), bz2.open), (("xz", "txz"), lzma.open)) if name.endswith(end)), open)
        try:
            with packed(path, "rb") as source, tarfile.open(fileobj=_InTime(source, until), mode="r|") as archive:
                for entry in archive:
                    # Tar remembers all entries, and they are not needed.
                    archive.members = []
                    if len(found) >= MOST_NAMES:
                        return found, True
                    if not entry.isdir():
                        found.append((entry.name, entry.size))
        except TimeoutError:
            return found, True
        except _TROUBLE:
            return (found, True) if found else None
        return found, False
    with open(path, "rb") as source:
        if source.read(4) not in (b"PK\x03\x04", b"PK\x05\x06"):
            return None
    try:
        with zipfile.ZipFile(path) as archive:
            found = [(entry.filename, entry.file_size) for entry in archive.infolist() if not entry.is_dir()]
    except _TROUBLE:
        return None
    return found, False


# Show what is in an archive.
def _archive_page(found: list[tuple[str, int]], more: bool) -> list:
    count = f"{len(found)} file{'' if len(found) == 1 else 's'}"
    title = f"Archive · at least {count}" if more else f"Archive · {count} · {_amount(sum(size for _name, size in found))} unpacked"
    rows = tuple((_clean(name).replace("\n", " "), _amount(size)) for name, size in found[:MOST_NAMES])
    left = len(found) - len(rows)
    blocks = [say(title), *([Grid(rows, header=False, above=4.0)] if rows else [])]
    return [*blocks, say(GOES_ON if more else f"and {left} more")] if more or left else blocks


# ---- any file ----


# Show the bytes of a file.
def _bytes_page(name: str, data: bytes, size: int, packed: bool = False) -> list:
    kind = mimetypes.guess_type(name)[0]
    told = "bytes" if size < 1024 else f"bytes ({_amount(size)})"
    title = " · ".join(part for part in (kind, None if packed else f"{size} {told}") if part)
    blocks = [say(title or "Bytes"), Dump(data, above=4.0)]
    return [*blocks, say(GOES_ON)] if packed and len(data) >= MOST_BYTES or size > len(data) and not packed else blocks


# Files that become a picture, so that they are worth a look from far away.
DRAWN = (*IMAGE_EXTENSIONS, *FONT_EXTENSIONS, *PDF, *MEDIA)


# Say whether a file is a SQLite database. Their endings differ, so look inside.
def _is_database(path: Path) -> bool:
    try:
        with open(path, "rb") as source:
            return source.read(len(MARK)) == MARK
    except OSError:
        return False


# Say whether reading a file takes long, so that it has to be done in the background.
def is_slow(path: Path, look: str, whole: bool = False) -> bool:
    if look.startswith(ROWS):
        return True
    if look not in ("preview", RENDERED) and not whole:
        return False
    try:
        # Not even the first bytes of a pipe may be asked for.
        if not stat.S_ISREG(path.stat().st_mode):
            return False
    except (OSError, ValueError):
        return False
    return whole or look == RENDERED or path.name.lower().endswith((*OFFICE, *PDF, *MEDIA)) or _is_database(path)


# Let a browser draw a page, or say why it cannot.
def _finished(path: Path, place: Path | None) -> Page:
    try:
        return web_pages.read_web_page(path, place) if place is not None else Page((say("…"),))
    except NotDone as reason:
        return Page((say("Cannot show this page", "wrong"), say(str(reason))))


# Read a file for which the quick ways are not enough, or give None when it is something else after all.
def _read_slowly(path: Path, name: str, part: int, place: Path, whole: bool = False) -> Page | None:
    if _is_database(path):
        return read_database(path, part, MOST_SCROLLED_ROWS, whole=True) if whole else read_database(path, part)
    if name.endswith(OFFICE):
        try:
            return read_document(path, part)
        except NotADocument:
            # What is in it can still be listed.
            return None
    if name.endswith((*PDF, *MEDIA)):
        try:
            return (read_pdf if name.endswith(PDF) else read_media)(path, part, place)
        except NotDone as reason:
            return Page((say("Cannot show this file", "wrong"), say(str(reason))))
    return None


# Read a file into a page. The look is "preview", "text" or "bytes", and the part is a page, a sheet or a table.
# Pictures that have to be made go to the given folder. Without one, slow files are not read. For a card that scrolls, much more is read.
def read_page(path: Path, look: str, part: int = 1, place: Path | None = None, whole: bool = False) -> Page:
    try:
        about = path.stat()
        if stat.S_ISDIR(about.st_mode):
            return Page((say(f"Folder: {path.name}", "text"), say("Enter it to see what is inside")))
        # Reading a pipe or a device may wait forever.
        if not stat.S_ISREG(about.st_mode):
            return Page((say("This is no ordinary file, so it is not opened"),))
        if not about.st_size:
            return Page((say("Empty file"),))
        if look == RENDERED:
            return _finished(path, place)
        if look.startswith(ROWS):
            return read_portion(path, part, int(look.rpartition(" ")[2]))
        slow = _read_slowly(path, path.name.lower(), part, place, whole) if look == "preview" and place is not None else None
        return slow or _read_file(path, path.name.lower(), about.st_size, look, whole)
    except _TROUBLE as error:
        return Page((say("Cannot read file", "wrong"), say(str(getattr(error, "strerror", None) or error))))


# Read an ordinary file that has something in it.
def _read_file(path: Path, name: str, size: int, look: str, whole: bool = False) -> Page:
    packed, most = False, MOST_SCROLLED_BYTES if whole and look != "bytes" else MOST_BYTES
    if look == "preview":
        if Path(name).suffix in IMAGE_EXTENSIONS | FONT_EXTENSIONS:
            return Page(picture=True)
        listed = _names_in(path, name)
        if listed is not None:
            return Page(tuple(_archive_page(*listed)))
    with open(path, "rb") as source:
        data = source.read(most)
    more = size > len(data)
    unpack = _PACKED.get(Path(name).suffix)
    if look == "preview" and unpack is not None and not _TAR.search(name):
        try:
            with unpack(path, "rb") as source:
                data = source.read(most)
                more, packed, name = bool(source.read(1)), True, name.rpartition(".")[0]
        except _TROUBLE:
            # What only looks like a packed file is shown as it is.
            pass
    text = decode_start(data, more) if look != "bytes" else None
    if text is None:
        return Page(tuple(_bytes_page(name, data, size, packed)))
    words, foreign = text
    warning = [say("not UTF-8, so some letters may be wrong")] if foreign else []
    return Page((*warning, *_text_page(name, words, more, look, whole)))

