"""Preview of files that need more work: office documents, databases, PDF, video and sound."""

import shutil
import sqlite3
import subprocess
import time
import zipfile

import pytest
from PIL import Image, ImageDraw

from workspace_shell_dpg import media
from workspace_shell_dpg.drawing import Picture, Words, draw_canvas
from workspace_shell_dpg.menu import build_context_menu, set_part_command, set_representation_command
from workspace_shell_dpg.page import Dump, Grid, Row
from workspace_shell_dpg.session import CanvasSession
from workspace_shell_dpg.shelf import Shelf
from workspace_shell_dpg.views import read_page

needs_pdf = pytest.mark.skipif(shutil.which("pdftoppm") is None, reason="needs Poppler")
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")


# Read a file as a preview.
def read(path, part=1, place=None):
    return read_page(path, "preview", part, place or path.parent)


# Give the words of a page, one line for each row.
def text(page):
    lines = []
    for block in page.blocks:
        if isinstance(block, Row):
            lines.append("".join(span.text for span in block.spans))
        elif isinstance(block, Grid):
            lines += [" | ".join(cells) for cells in block.rows]
    return "\n".join(lines)


# Write an archive from names and contents, which is what office documents are.
def pack(path, **parts):
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in parts["files"].items():
            archive.writestr(name, content)
    return path


W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
R = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
S = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
A = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
RELS = 'xmlns="http://schemas.openxmlformats.org/package/2006/relationships"'
O = " ".join(
    f'xmlns:{name}="urn:oasis:names:tc:opendocument:xmlns:{rest}:1.0"'
    for name, rest in (("office", "office"), ("text", "text"), ("table", "table"), ("style", "style"), ("draw", "drawing"), ("presentation", "presentation"), ("fo", "xsl-fo-compatible"))
)


# Give the relations between the parts of an office document.
def rels(**targets):
    return f"<Relationships {RELS}>" + "".join(f'<Relationship Id="{name}" Target="{to}"/>' for name, to in targets.items()) + "</Relationships>"


# ---- words ----


# Headings are known by the name of their style, which has another id in every language.
def test_docx(tmp_path):
    body = (
        '<w:p><w:pPr><w:pStyle w:val="Nagwek1"/></w:pPr><w:r><w:t>Title</w:t></w:r></w:p>'
        '<w:p><w:r><w:t xml:space="preserve">Some </w:t></w:r><w:r><w:rPr><w:b/></w:rPr><w:t>bold</w:t></w:r><w:r><w:rPr><w:b w:val="0"/></w:rPr><w:t xml:space="preserve"> words</w:t></w:r>'
        "<w:del><w:r><w:delText>old</w:delText></w:r></w:del></w:p>"
        '<w:p><w:pPr><w:numPr><w:ilvl w:val="1"/></w:numPr></w:pPr><w:hyperlink><w:r><w:t>inner</w:t></w:r></w:hyperlink></w:p>'
        "<w:tbl><w:tr><w:tc><w:p><w:r><w:t>a</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>b</w:t></w:r></w:p></w:tc></w:tr></w:tbl>"
    )
    styles = '<w:style w:styleId="Nagwek1"><w:name w:val="heading 1"/></w:style>'
    page = read(pack(tmp_path / "a.docx", files={"word/document.xml": f"<w:document {W}><w:body>{body}</w:body></w:document>", "word/styles.xml": f"<w:styles {W}>{styles}</w:styles>"}))
    assert text(page) == "Title\nSome bold words\n• inner\na | b"
    assert page.blocks[0].size > 1.3 and [span.font for span in page.blocks[1].spans] == ["plain", "bold", "plain"]
    assert page.blocks[2].indent > 8


# The same for Writer.
def test_odt(tmp_path):
    styles = '<style:style style:name="T1"><style:text-properties fo:font-weight="bold"/></style:style>'
    body = (
        '<text:h text:outline-level="2">Title</text:h><text:p>Some<text:s text:c="2"/><text:span text:style-name="T1">bold</text:span> words</text:p>'
        "<text:list><text:list-item><text:p>one</text:p><text:list><text:list-item><text:p>inner</text:p></text:list-item></text:list></text:list-item></text:list>"
        '<table:table><table:table-row><table:table-cell><text:p>a</text:p></table:table-cell><table:table-cell table:number-columns-repeated="2"><text:p>b</text:p></table:table-cell></table:table-row></table:table>'
    )
    content = f"<office:document-content {O}><office:automatic-styles>{styles}</office:automatic-styles><office:body><office:text>{body}</office:text></office:body></office:document-content>"
    page = read(pack(tmp_path / "a.odt", files={"content.xml": content}))
    assert text(page) == "Title\nSome  bold words\n• one\n• inner\na | b | b"
    assert ("bold", "bold") in [(span.text, span.font) for span in page.blocks[1].spans]


# ---- sheets ----


# Write a workbook with two sheets. Its second part has a gap, a date, a truth and shared words.
@pytest.fixture
def workbook(tmp_path):
    rows = (
        '<row r="1"><c r="A1" t="s"><v>1</v></c><c r="C1" t="inlineStr"><is><t>inline</t></is></c></row>'
        '<row r="3"><c r="A3"><v>1.50</v></c><c r="B3" s="1"><v>45292</v></c><c r="C3" t="b"><v>1</v></c><c r="D3" t="str"><f>x</f><v>said</v></c></row>'
    )
    return pack(tmp_path / "a.xlsx", files={
        "xl/workbook.xml": f'<workbook {S} {R}><sheets><sheet name="Empty" r:id="r1"/><sheet name="Costs" r:id="r2"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": rels(r1="worksheets/sheet1.xml", r2="/xl/worksheets/sheet2.xml"),
        "xl/worksheets/sheet1.xml": f"<worksheet {S}><sheetData/></worksheet>",
        "xl/worksheets/sheet2.xml": f"<worksheet {S}><sheetData>{rows}</sheetData></worksheet>",
        "xl/sharedStrings.xml": f"<sst {S}><si><t>no</t></si><si><r><t>two </t></r><r><t>parts</t></r></si></sst>",
        "xl/styles.xml": f'<styleSheet {S}><cellXfs><xf numFmtId="0"/><xf numFmtId="14"/></cellXfs></styleSheet>',
    })


# A sheet looks like a sheet: letters above, numbers at the side, and everything at its place.
def test_xlsx(workbook):
    page = read(workbook, 2)
    assert (page.part, page.parts, page.part_name) == (2, 2, "sheet")
    assert text(page) == "Sheet 2 of 2 · Costs\n | A | B | C | D\n1 | two parts |  | inline | \n3 | 1.5 | 2024-01-01 | yes | said"
    assert "This sheet is empty" in text(read(workbook, 1))
    # There is no third sheet, so the last one is shown.
    assert read(workbook, 9).part == 2 and read(workbook, -4).part == 1


# In Calc one record can stand for a million empty rows.
def test_ods(tmp_path):
    empty = '<table:table-row table:number-rows-repeated="1048000"><table:table-cell table:number-columns-repeated="16000"/></table:table-row>'
    rows = '<table:table-row><table:table-cell table:number-columns-repeated="2"><text:p>x</text:p></table:table-cell><table:table-cell/><table:table-cell><text:p>7</text:p></table:table-cell></table:table-row>'
    sheets = "".join(f'<table:table table:name="{name}">{rows}{empty}</table:table>' for name in ("One", "Two"))
    began = time.perf_counter()
    page = read(pack(tmp_path / "a.ods", files={"content.xml": f"<office:document-content {O}><office:body><office:spreadsheet>{sheets}</office:spreadsheet></office:body></office:document-content>"}), 2)
    assert text(page) == "Sheet 2 of 2 · Two\n | A | B | C | D\n1 | x | x |  | 7"
    assert time.perf_counter() - began < 0.5


# ---- slides ----


# Slides come in the order of the talk, not in that of their files.
def test_pptx(tmp_path):
    shape = lambda words, kind="": f'<p:sp><p:nvSpPr><p:nvPr>{kind}</p:nvPr></p:nvSpPr><p:txBody><a:p><a:r><a:t>{words}</a:t></a:r></a:p></p:txBody></p:sp>'
    slide = lambda *shapes: f"<p:sld {A}><p:cSld><p:spTree>{''.join(shapes)}</p:spTree></p:cSld></p:sld>"
    path = pack(tmp_path / "a.pptx", files={
        "ppt/presentation.xml": f'<p:presentation {A} {R}><p:sldIdLst><p:sldId id="1" r:id="r9"/><p:sldId id="2" r:id="r1"/></p:sldIdLst></p:presentation>',
        "ppt/_rels/presentation.xml.rels": rels(r1="slides/slide1.xml", r9="slides/slide2.xml"),
        "ppt/slides/slide1.xml": slide(shape("last")),
        "ppt/slides/slide2.xml": slide(shape("words"), shape("Hello", '<p:ph type="title"/>')),
    })
    first = read(path)
    assert text(first) == "Slide 1 of 2\nHello\n• words" and first.blocks[1].size > 1.3
    assert text(read(path, 2)) == "Slide 2 of 2\n• last"


# The same for Impress.
def test_odp(tmp_path):
    frame = lambda words, kind: f'<draw:frame presentation:class="{kind}"><draw:text-box><text:p>{words}</text:p></draw:text-box></draw:frame>'
    pages = f'<draw:page>{frame("words", "outline")}{frame("Hello", "title")}</draw:page><draw:page/>'
    path = pack(tmp_path / "a.odp", files={"content.xml": f"<office:document-content {O}><office:body><office:presentation>{pages}</office:presentation></office:body></office:document-content>"})
    assert text(read(path)) == "Slide 1 of 2\nHello\n• words"
    assert "no words" in text(read(path, 2))


# What is damaged, locked or old says so, or shows what it is made of.
def test_odd_documents(tmp_path):
    (tmp_path / "old.xls").write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 600)
    assert "old format" in text(read(tmp_path / "old.xls"))
    assert "Archive" in text(read(pack(tmp_path / "a.docx", files={"other.xml": "<a/>"})))
    assert "Archive" in text(read(pack(tmp_path / "b.docx", files={"word/document.xml": "<a"})))
    (tmp_path / "c.xlsx").write_text("just words")
    assert "just words" in text(read(tmp_path / "c.xlsx"))
    # A few letters that would grow to gigabytes.
    bomb = '<!DOCTYPE a [<!ENTITY a "aaaaaaaaaa">' + "".join(f'<!ENTITY {chr(98 + n)} "{f"&{chr(97 + n)};" * 10}">' for n in range(9)) + "]>"
    assert "Archive" in text(read(pack(tmp_path / "d.docx", files={"word/document.xml": f"{bomb}<w:document {W}><w:body><w:p><w:r><w:t>&j;</w:t></w:r></w:p></w:body></w:document>"})))


# ---- databases ----


# First the tables with their sizes, then each table. Nothing is written, not even beside the file.
def test_sqlite(tmp_path):
    path = tmp_path / "a.data"
    with sqlite3.connect(path) as base:
        base.execute("create table people (name text, age int, photo blob, note)")
        base.executemany("insert into people values (?,?,?,?)", [("Ann", 30, b"123", None), ("Bob\nC", 4, None, "x" * 5000)])
        base.execute('create table "odd "" name" (a)')
        base.execute("create view seen as select name from people")
    base.close()
    before = {one.name: one.stat().st_mtime_ns for one in tmp_path.iterdir()}
    first = read(path)
    assert text(first) == 'SQLite database · 2 tables, 1 view\ntable | rows\npeople | 2\nodd " name | 0\nseen | view'
    assert (first.parts, first.part_name) == (4, "table")
    lines = text(read(path, 2)).split("\n")
    assert lines[:3] == ["Table 1 of 3 · people", "name | age | photo | note", "Ann | 30 | 3 bytes | "] and lines[3].startswith("Bob C | 4 |  | xxx") and len(lines[3]) < 400
    assert "This table is empty" in text(read(path, 3)) and "Ann" in text(read(path, 4))
    assert {one.name: one.stat().st_mtime_ns for one in tmp_path.iterdir()} == before


# A view that never ends is stopped, and a damaged database says so.
def test_odd_databases(tmp_path, monkeypatch):
    monkeypatch.setattr("workspace_shell_dpg.databases.READ_TIME", 0.2)
    path = tmp_path / "a.db"
    with sqlite3.connect(path) as base:
        base.execute("create view endless as with recursive n(x) as (select 1 union all select x+1 from n) select sum(x) from n")
        base.execute("create table t (a)")
    base.close()
    began = time.perf_counter()
    assert "too long" in text(read(path, 3)) and time.perf_counter() - began < 2
    (tmp_path / "b.db").write_bytes(b"SQLite format 3\0" + b"\x07" * 900)
    assert "Cannot read" in text(read(tmp_path / "b.db"))


# ---- PDF, video, sound ----


# Write a PDF in which every page has another colour.
def pdf(path, *colours):
    pages = [Image.new("RGB", (300, 400), colour) for colour in colours]
    pages[0].save(path, save_all=True, append_images=pages[1:])
    return path


# A page of a PDF becomes a picture.
@needs_pdf
def test_pdf(tmp_path):
    page = read(pdf(tmp_path / "a.pdf", "red", "blue"), 2)
    assert text(page).startswith("Page 2 of 2") and (page.part, page.parts, page.part_name) == (2, 2, "page")
    with Image.open(page.image) as image:
        red, green, blue = image.convert("RGB").getpixel((50, 50))
        assert max(image.size) == media.PDF_SIDE and blue > 200 and red < 60
    (tmp_path / "b.pdf").write_bytes(b"%PDF-1.4 nonsense")
    assert "Cannot" in text(read(tmp_path / "b.pdf"))


# Make a short film or a sound.
def record(path, *how):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *how, str(path)], check=True)
    return path


# A film shows its facts and pictures from all of its length.
@needs_ffmpeg
def test_video(tmp_path):
    path = record(tmp_path / "a.mp4", "-f", "lavfi", "-i", "color=red:s=160x90:d=2[a];color=blue:s=160x90:d=2[b];[a][b]concat", "-pix_fmt", "yuv420p")
    page = read(path)
    assert "0:04" in text(page) and "160 × 90" in text(page)
    with Image.open(page.image) as image:
        wide, high = image.size
        first, last = image.convert("RGB").getpixel((wide // 6, high // 4)), image.convert("RGB").getpixel((wide * 5 // 6, high * 3 // 4))
    assert first[0] > 150 > first[2] and last[2] > 150 > last[0]


# A sound shows its facts and how loud it is. A name that looks like an order changes nothing.
@needs_ffmpeg
def test_sound(tmp_path):
    path = record(tmp_path / "file:-i %d.flac", "-f", "lavfi", "-i", "sine=440:d=3", "-metadata", "artist=Ann", "-metadata", "title=Hum")
    page = read(path)
    assert "0:03" in text(page) and "Ann · Hum" in text(page) and page.image is not None
    (tmp_path / "b.mp3").write_text("no sound")
    assert "Cannot" in text(read(tmp_path / "b.mp3")) and str(tmp_path) not in text(read(tmp_path / "b.mp3"))
    # A list of addresses is not followed.
    (tmp_path / "c.mp4").write_text("#EXTM3U\n#EXTINF:1,\nhttp://127.0.0.1:9/a.ts\n")
    assert read(tmp_path / "c.mp4").image is None


# Without the program the card says what is missing.
def test_a_missing_program(tmp_path, monkeypatch):
    monkeypatch.setattr(media.shutil, "which", lambda name: None)
    assert "poppler-utils" in text(read(pdf(tmp_path / "a.pdf", "red")))
    (tmp_path / "a.mp3").write_text("x")
    assert "ffmpeg" in text(read(tmp_path / "a.mp3"))


# A program that does not come to an end is ended.
def test_a_program_that_hangs(tmp_path):
    began = time.perf_counter()
    with pytest.raises(media.NotDone):
        media.run_tool(["sleep", "60"], limit=0.2)
    assert time.perf_counter() - began < 2


# ---- in the background and on the card ----


# Look at a card until something holds.
def until(session, check):
    deadline = time.time() + 15
    while not check():
        assert time.time() < deadline, "it took too long"
        session.tick()
        time.sleep(0.01)


# Give what is written on the canvas.
def written(session):
    return "\n".join(op.text for op in draw_canvas(session, 2000, 1500) if isinstance(op, Words))


# Slow files come later, and pages can be turned. The window is told when to draw again.
def test_turning_pages(session, world, workbook):
    shutil.copy(workbook, world / "a.xlsx")
    session.reload()
    session.run(set_representation_command("fs:a.xlsx", "preview"))
    card = session.scene.card_by_id("fs:a.xlsx")
    card.w, card.h = 500, 300
    assert "…" in written(session)
    until(session, lambda: "Sheet 1 of 2" in written(session))
    menu = {item.label: item for item in build_context_menu(card, session.registry, part=session.part_of(card)).items}
    assert not menu["Previous sheet   PgUp"].enabled
    assert session.run(menu["Next sheet   PgDn"].action.build_command()).ok
    # Until the new one is there, the old one stays.
    assert "Sheet 1 of 2" in written(session)
    until(session, lambda: "two parts" in written(session))
    assert not session.turn_page(card, 1) and "last sheet" in session.message
    session.flush()
    assert CanvasSession(world).scene.card_by_id("fs:a.xlsx").extra["part"] == 2
    session.undo()
    until(session, lambda: "Sheet 1 of 2" in written(session))
    assert not session.run(set_part_command("fs:a.xlsx", 0)).ok
    session.close()


# A picture that was made lies under the facts, and its folder goes with the window.
@needs_pdf
def test_a_pdf_on_the_card(session, world):
    pdf(world / "a.pdf", "red")
    session.reload()
    session.run(set_representation_command("fs:a.pdf", "preview"))
    card = session.scene.card_by_id("fs:a.pdf")
    card.w, card.h = 400, 400

    # Find the picture on the canvas.
    def picture():
        return next((op for op in draw_canvas(session, 2000, 1500) if isinstance(op, Picture) and op.key[0] != "icon"), None)

    until(session, picture)
    shown = picture()
    line = next(op for op in draw_canvas(session, 2000, 1500) if isinstance(op, Words) and "Page 1 of 1" in op.text)
    assert shown.whole and shown.y1 > line.y and str(world) not in shown.path
    session.close()
    from pathlib import Path

    assert not Path(shown.path).parent.exists()


# What fails in the background is shown and does not end it for others.
def test_a_fault_in_the_background(tmp_path, monkeypatch, workbook):
    from workspace_shell_dpg import shelf as shelves

    real = shelves.read_page
    monkeypatch.setattr(shelves, "read_page", lambda path, *args: 1 / 0 if path.name == "bad.xlsx" else real(path, *args))
    shutil.copy(workbook, tmp_path / "bad.xlsx")
    shelf = Shelf()
    deadline = time.time() + 10
    shown = {}
    while len(shown) < 2 and time.time() < deadline:
        shelf.begin()
        for path in (tmp_path / "bad.xlsx", workbook):
            page = shelf.page(path, "preview")
            if page is not None:
                shown[path.name] = text(page)
        time.sleep(0.01)
    shelf.close()
    assert "Cannot" in shown["bad.xlsx"] and "Sheet 1" in shown["a.xlsx"]
