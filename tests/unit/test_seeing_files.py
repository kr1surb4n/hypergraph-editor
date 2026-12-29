"""Preview: every file is shown in the way that fits it, and as bytes when nothing else does."""

import gzip
import io
import os
import tarfile
import time
import zipfile

import pytest
from PIL import Image

from workspace_shell_dpg.drawing import Box, Picture, Words, draw_canvas
from workspace_shell_dpg.image_preview import decode_image_for_card
from workspace_shell_dpg.menu import build_context_menu, set_representation_command
from workspace_shell_dpg.page import Dump, Grid, Row, lay_out
from workspace_shell_dpg.text_layout import font_file, line_factor, text_width
from workspace_shell_dpg.views import read_page


# Write a file and read it as a page.
def page(folder, name, content, look="preview"):
    path = folder / name
    path.write_bytes(content if isinstance(content, bytes) else content.encode())
    return read_page(path, look)


# Give the words of a page, one line for each row.
def text(page):
    lines = []
    for block in page.blocks:
        if isinstance(block, Row):
            lines.append("".join(span.text for span in block.spans))
        elif isinstance(block, Grid):
            lines += [" | ".join(cells) for cells in block.rows]
    return "\n".join(lines)


# Find the style and the font of some words on a page.
def look_of(page, words):
    return next((span.style, span.font) for block in page.blocks if isinstance(block, Row) for span in block.spans if words in span.text)


# Give the only table of a page.
def table(page):
    return next(block for block in page.blocks if isinstance(block, Grid))


# ---- text and code ----


# Code has colours and letters of equal width, and no letter gets lost.
def test_code(tmp_path):
    source = "# say hello\ndef hello(name):\n\treturn 'hi ' + name  # żółć\n\n\nx = 12\n"
    shown = page(tmp_path, "a.py", source)
    assert text(shown) == source.replace("\t", "    ").rstrip("\n")
    assert look_of(shown, "def") == ("keyword", "mono") and look_of(shown, "hello")[1] == "mono"
    assert look_of(shown, "say")[0] == "comment" and look_of(shown, "hi")[0] == "string" and look_of(shown, "12")[0] == "number"


# A script without an ending is known by its first line, and other names by themselves.
@pytest.mark.parametrize("name, content", [("run", "#!/bin/bash\nif true; then echo; fi\n"), ("Makefile", "all:\n\techo hi\n"), ("a.json", '{"a": 1}')])
def test_other_code(tmp_path, name, content):
    shown = page(tmp_path, name, content)
    assert len({span.style for block in shown.blocks for span in block.spans}) > 1


# Ordinary text looks like a note. Only its beginning is read, and that is said.
def test_plain_text(tmp_path):
    assert look_of(page(tmp_path, "a.txt", "some words"), "some") == ("text", "plain")
    long = page(tmp_path, "b.txt", "line\n" * 100_000)
    assert len(long.blocks) < 1000 and text(long).endswith("… goes on")
    assert "goes on" not in text(page(tmp_path, "c.txt", "line\n" * 5))
    assert text(page(tmp_path, "d.txt", "")) == "Empty file"
    # The cut may go through a letter of two bytes, and that is no reason to think it is no text.
    assert "ż" in text(page(tmp_path, "e.txt", "x" + "ż" * 20_000))


# Other ways to write letters are understood.
@pytest.mark.parametrize("data, words", [("\ufeffhej".encode(), "hej"), ("zażółć".encode("utf-16"), "zażółć"), ("caf\xe9 is open".encode("latin-1"), "café is open")])
def test_encodings(tmp_path, data, words):
    shown = page(tmp_path, "a.txt", data)
    assert words in text(shown) and "\ufeff" not in text(shown)
    assert ("not UTF-8" in text(shown)) == (words == "café is open")


# ---- Markdown ----


MARKDOWN = """---
title: x
---
# Big *title*

Some **bold** and *soft* words, `code` and
a [link](http://example.org) on two lines. Snake_case_name stays, 2 * 3 * 4 too.

- one
  - [x] inner
2. two

> wise words

| a | b |
|---|--:|
| 1 | **2** |

```python
def f(): pass
```

***
Under
=====
"""


# Markdown looks like what it means, without its signs.
def test_markdown(tmp_path):
    shown = page(tmp_path, "a.md", MARKDOWN)
    words = text(shown)
    assert "Some bold and soft words, code and a link on two lines. Snake_case_name stays, 2 * 3 * 4 too." in words
    title = next(block for block in shown.blocks if isinstance(block, Row) and "Big" in block.spans[0].text)
    assert title.size > 1.3 and "Big title" in words and "#" not in words and "=====" not in words and "```" not in words
    assert look_of(shown, "bold")[1] == "bold" and look_of(shown, "code")[1] == "mono" and look_of(shown, "link")[0] == "link"
    assert look_of(shown, "def") == ("keyword", "mono")
    assert table(shown).rows == (("a", "b"), ("1", "2"))
    items = {"".join(span.text for span in block.spans): block.indent for block in shown.blocks if isinstance(block, Row)}
    assert items["• one"] < items["☑ inner"] and "2. two" in items and items["wise words"] > 0


# Its source is another look, with every sign in it.
def test_source_text(tmp_path):
    shown = page(tmp_path, "a.md", MARKDOWN, look="text")
    assert text(shown) == MARKDOWN.rstrip("\n")
    assert text(page(tmp_path, "a.csv", "a,b\n1,2\n", look="text")) == "a,b\n1,2"


# Odd Markdown is still shown, and quickly.
@pytest.mark.parametrize("content", ["**" * 8000, "[" * 16000, "`" * 16000, "*_" * 8000, "> " * 8000, "|" * 16000 + "\n" + "|-" * 8000, "```", "- " * 8000, "![](", "#", "\\", "<" * 16000])
def test_odd_markdown(tmp_path, content):
    began = time.perf_counter()
    shown = page(tmp_path, "a.md", content)
    lay_out(shown, 300, 400, 13)
    assert time.perf_counter() - began < 1.5


# ---- tables ----


# The sign between the columns is found out, and quotes are understood.
@pytest.mark.parametrize("sign", [",", ";", "\t", "|"])
def test_tables(tmp_path, sign):
    shown = page(tmp_path, "a.tsv" if sign == "\t" else "a.csv", f'name{sign}size\n"a{sign} b"{sign}12\nc{sign}1.5\n')
    assert table(shown).rows == (("name", "size"), (" ".join(f"a{sign} b".split()), "12"), ("c", "1.5"))
    # Numbers stand at the right side of their column.
    shapes = lay_out(shown, 500, 300, 13)
    right = {shape.x + text_width(shape.text, shape.size) for shape in shapes if getattr(shape, "text", "") in ("12", "1.5")}
    assert max(right) - min(right) < 0.01


# Rows of different lengths, one column, and a line break inside quotes.
def test_odd_tables(tmp_path):
    assert table(page(tmp_path, "a.csv", 'a,b\n1\n1,2,3\n"x\ny",z\n')).rows == (("a", "b", ""), ("1", "", ""), ("1", "2", "3"), ("x y", "z", ""))
    assert table(page(tmp_path, "b.csv", "only\none\n")).rows == (("only",), ("one",))
    many = lay_out(page(tmp_path, "c.csv", ",".join(f"column{n}" for n in range(60)) + "\n"), 300, 200, 13)
    assert any("more" in shape.text for shape in many if hasattr(shape, "text"))
    assert all(shape.x + text_width(shape.text, shape.size, shape.font) <= 301 for shape in many if hasattr(shape, "text"))


# ---- archives ----


# Names and sizes of what is inside. Nothing is unpacked, whatever the names say.
def test_zip(tmp_path):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("docs/a.txt", "x" * 2048)
        archive.writestr("../../evil\x1b[31m.txt", "x")
        archive.mkdir("empty")
    shown = page(tmp_path, "a.jar", data.getvalue())
    assert "docs/a.txt | 2.0 KB" in text(shown) and "2 files" in text(shown) and "\x1b" not in text(shown)
    assert [path.name for path in tmp_path.iterdir()] == ["a.jar"]
    # A damaged one is shown as what it is: bytes.
    assert any(isinstance(block, Dump) for block in page(tmp_path, "b.zip", data.getvalue()[:60]).blocks)


# The same for tar, packed or not.
@pytest.mark.parametrize("name, how", [("a.tar", "w"), ("a.tar.gz", "w:gz"), ("a.tgz", "w:gz"), ("a.tar.bz2", "w:bz2"), ("a.tar.xz", "w:xz")])
def test_tar(tmp_path, name, how):
    with tarfile.open(tmp_path / name, how) as archive:
        entry = tarfile.TarInfo("docs/a.txt")
        entry.size = 2048
        archive.addfile(entry, io.BytesIO(b"x" * 2048))
    assert "docs/a.txt | 2.0 KB" in text(read_page(tmp_path / name, "preview"))


# A huge archive does not hold up the window, and does not pretend to be complete.
def test_a_huge_archive(tmp_path, monkeypatch):
    monkeypatch.setattr("workspace_shell_dpg.views.ARCHIVE_TIME", 0.02)
    with tarfile.open(tmp_path / "a.tar.gz", "w:gz", compresslevel=1) as archive:
        for name in ("first", "second", "third"):
            entry = tarfile.TarInfo(name)
            entry.size = 400_000_000 if name == "second" else 5
            archive.addfile(entry, open("/dev/zero", "rb"))
    began = time.perf_counter()
    shown = read_page(tmp_path / "a.tar.gz", "preview")
    assert time.perf_counter() - began < 1.0
    assert "first" in text(shown) and "third" not in text(shown) and "goes on" in text(shown)


# One packed file is shown by its content.
def test_one_packed_file(tmp_path):
    assert look_of(page(tmp_path, "a.py.gz", gzip.compress(b"def f(): pass")), "def") == ("keyword", "mono")
    assert "goes on" in text(page(tmp_path, "b.txt.gz", gzip.compress(b"0\n" * 50_000_000, 1)))


# A damaged one is shown as bytes, whatever part of it is damaged.
def test_a_damaged_packed_file(tmp_path):
    data = gzip.compress(bytes(range(256)) * 50 + b"words " * 500)
    for place in range(10, len(data), 7):
        broken = data[:place] + bytes([data[place] ^ 255]) + data[place + 1 :]
        assert page(tmp_path, "a.gz", broken).blocks


# ---- pictures, SVG and fonts ----


# A preview shows the whole picture; the look Image still fills the card.
def test_pictures(session, world):
    Image.new("RGB", (400, 100), "red").save(world / "wide.png")
    session.reload()
    for look, whole in (("preview", True), ("image", False)):
        session.run(set_representation_command("fs:wide.png", look))
        picture = next(op for op in draw_canvas(session, 2000, 1500) if isinstance(op, Picture) and op.key[0] != "icon")
        assert picture.whole == whole


# SVG becomes a picture of a sensible size, whatever size it asks for.
@pytest.mark.parametrize("size", ['width="10" height="20"', 'width="1000000" height="10"', 'width="1" height="900000"', 'viewBox="0 0 30 60"', ""])
def test_svg(tmp_path, size):
    (tmp_path / "a.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" {size}><rect width="100%" height="100%" fill="red"/></svg>')
    pixels, width, height, reason = decode_image_for_card(tmp_path, "a.svg", "file")
    assert reason is None and 1 <= width <= 1024 and 1 <= height <= 1024 and len(pixels) == width * height * 4
    assert pixels[:4] == [1.0, 0.0, 0.0, 1.0]
    assert page(tmp_path, "b.svg", "<svg/>").picture and not page(tmp_path, "b.svg", "<svg/>", look="text").picture


# The window has to draw words as wide as they were measured. It takes the exact height of a line for that.
def test_the_size_of_letters():
    assert line_factor() == pytest.approx(1.1641, abs=0.0005) and line_factor("mono") == pytest.approx(1.1641, abs=0.0005)


# Damaged SVG and fonts say so.
def test_damaged_pictures(tmp_path):
    for name in ("a.svg", "a.ttf"):
        (tmp_path / name).write_text("no such thing")
        assert decode_image_for_card(tmp_path, name, "file")[3]


# A font is shown by a sample.
def test_fonts(tmp_path):
    (tmp_path / "a.ttf").write_bytes(open(font_file(), "rb").read())
    assert read_page(tmp_path / "a.ttf", "preview").picture
    pixels, width, height, reason = decode_image_for_card(tmp_path, "a.ttf", "file")
    # Some points are letters and some are not.
    assert reason is None and width > height and 0.0 < sum(pixels[3::4]) / (width * height) < 0.5


# ---- bytes and what is no file ----


# What nothing else fits is shown as numbers and letters, as many in a row as there is room for.
def test_bytes(tmp_path):
    data = bytes(range(256))
    shown = page(tmp_path, "a.bin", data)
    dump = next(block for block in shown.blocks if isinstance(block, Dump))
    assert dump.data == data and "256 bytes" in text(shown)
    for width, count in ((900, 16), (330, 8), (200, 4)):
        lines = [shape.text for shape in lay_out(shown, width, 4000, 13) if hasattr(shape, "text")]
        assert " ".join(f"{one:02x}" for one in data[:count]) in lines and "ABC" in "".join(lines)
        assert f"{count:06x}" in lines
    # Any file can be looked at like this.
    assert any(isinstance(block, Dump) for block in page(tmp_path, "a.txt", "words", look="bytes").blocks)


# Reading a pipe between programs would wait forever, so it is not opened.
def test_what_is_no_file(tmp_path):
    os.mkfifo(tmp_path / "pipe")
    assert "no ordinary file" in text(read_page(tmp_path / "pipe", "preview"))
    assert "Cannot read" in text(read_page(tmp_path / "nothing", "preview"))
    (tmp_path / "sub").mkdir()
    assert "Folder" in text(read_page(tmp_path / "sub", "preview"))


# ---- on the card ----


# The words are drawn with their colours and fonts, inside the card.
def test_on_the_card(session, world):
    (world / "a.py").write_text("def hello(): return 1\n" * 50)
    session.reload()
    session.run(set_representation_command("fs:a.py", "preview"))
    card = session.scene.card_by_id("fs:a.py")
    card.w, card.h = 300, 200
    ops = draw_canvas(session, 2000, 1500)
    shown = [op for op in ops if isinstance(op, Words) and op.font == "mono"]
    assert len({op.color for op in shown}) > 2
    frame = next(op for op in ops if isinstance(op, Box) and op.x2 - op.x1 == 300)
    assert all(op.x + text_width(op.text, op.size, "mono") <= frame.x2 + 1 and op.y < frame.y2 for op in shown)
    # A changed file is shown anew.
    (world / "a.py").write_text("changed = True")
    assert any("changed" in op.text for op in draw_canvas(session, 2000, 1500) if isinstance(op, Words))


# The menu offers the bytes of every file, and the source only where the preview is something else.
def test_the_menu(session, world):
    (world / "b.md").write_text("x")
    session.reload()
    offered = {}
    for name in ("fs:a.txt", "fs:b.md", "fs:sub"):
        menu = build_context_menu(session.scene.card_by_id(name), session.registry)
        offered[name] = {look.label for item in menu.items for look in item.items}
    assert "Bytes" in offered["fs:a.txt"] and "Source text" not in offered["fs:a.txt"]
    assert {"Bytes", "Source text"} <= offered["fs:b.md"] and "Bytes" not in offered["fs:sub"]


# Many new previews do not hold up the window: what is not ready follows in the next pictures.
def test_many_at_once(session, world, monkeypatch):
    from workspace_shell_dpg import shelf

    slow = shelf.read_page
    monkeypatch.setattr(shelf, "read_page", lambda *args: time.sleep(0.03) or slow(*args))
    for number in range(8):
        (world / f"n{number}.txt").write_text(f"words{number}")
    session.reload()
    for number in range(8):
        session.run(set_representation_command(f"fs:n{number}.txt", "preview"))

    # Count the previews that are drawn.
    def ready():
        return sum(op.text.startswith("words") for op in draw_canvas(session, 3000, 3000) if isinstance(op, Words))

    session.tick()
    first = ready()
    assert 1 <= first < 8 and session.tick()
    for _picture in range(8):
        last = ready()
    assert last == 8 and not session.tick()
