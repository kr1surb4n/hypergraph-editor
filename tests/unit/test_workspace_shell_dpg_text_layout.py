from PIL import ImageFont

from workspace_shell_dpg.text_layout import layout_note_text, load_note_font, wrap_note_text


# Check that the font loader returns a font we can measure text with.
def test_load_note_font_returns_usable_font_without_raising():
    font = load_note_font(14)

    assert font is not None
    assert hasattr(font, "getlength") or hasattr(font, "getsize") or hasattr(font, "getbbox")


# Check that the font loader still returns a usable font when every font file is missing.
def test_load_note_font_falls_back_when_truetype_files_are_missing(monkeypatch):
    real_truetype = ImageFont.truetype

    # Fail only for font file paths, like a system with no matching font installed.
    def _missing_truetype(font=None, *args, **kwargs):
        if isinstance(font, (str, bytes)) or hasattr(font, "__fspath__"):
            raise OSError("font file missing")
        return real_truetype(font, *args, **kwargs)

    monkeypatch.setattr(ImageFont, "truetype", _missing_truetype)

    font = load_note_font(14)

    assert font is not None
    assert hasattr(font, "getlength") or hasattr(font, "getsize") or hasattr(font, "getbbox")


# Check that explicit newlines survive wrapping instead of being merged into one line.
def test_wrap_note_text_respects_explicit_newlines_and_width():
    font = load_note_font(14)

    lines = wrap_note_text("hello world\nagain", max_width_px=200, font=font)

    assert lines[0].startswith("hello")
    assert "again" in lines


# Check that blank paragraphs become blank lines rather than disappearing.
def test_wrap_note_text_preserves_blank_lines():
    font = load_note_font(14)

    lines = wrap_note_text("first\n\nthird", max_width_px=500, font=font)

    assert lines == ["first", "", "third"]


# Check that no wrapped line is wider than the requested pixel width.
def test_wrap_note_text_keeps_lines_within_max_width():
    font = load_note_font(14)
    text = "alpha beta gamma delta epsilon zeta eta theta"
    max_width_px = int(font.getlength("alpha beta"))

    lines = wrap_note_text(text, max_width_px=max_width_px, font=font)

    assert len(lines) > 1
    assert all(font.getlength(line) <= max_width_px for line in lines)


# Check that wrapping stops once the requested maximum number of lines is reached.
def test_wrap_note_text_clips_to_max_lines():
    font = load_note_font(14)

    lines = wrap_note_text("one two three four five six seven eight", max_width_px=30, font=font, max_lines=2)

    assert len(lines) == 2


# Check that a zero line limit returns no lines at all.
def test_wrap_note_text_zero_max_lines_returns_empty_list():
    font = load_note_font(14)

    assert wrap_note_text("anything at all", max_width_px=500, font=font, max_lines=0) == []


# Check that layout returns every wrapped line when there is plenty of height.
def test_layout_note_text_returns_all_lines_when_height_allows():
    font = load_note_font(14)

    lines = layout_note_text("one\ntwo\nthree", max_width_px=500, max_height_px=10000, font=font)

    assert lines == ["one", "two", "three"]


# Check that layout clips lines to the available height.
def test_layout_note_text_clips_lines_to_available_height():
    font = load_note_font(14)
    text = "line\n" * 50

    lines = layout_note_text(text, max_width_px=300, max_height_px=24, font=font, line_spacing=2)

    assert isinstance(lines, list)
    assert len(lines) >= 0
    assert len(lines) < 50


# Check that only the lines that truly fit the height are returned.
def test_layout_note_text_returns_only_lines_that_fit():
    font = load_note_font(14)

    # A height of 18 px holds one line for the supported fonts but not two lines plus spacing.
    lines = layout_note_text("one\ntwo\nthree", max_width_px=500, max_height_px=18, font=font, line_spacing=4)

    assert lines == ["one"]


# Check that a height smaller than one line returns no lines.
def test_layout_note_text_returns_nothing_when_height_is_too_small():
    font = load_note_font(14)

    assert layout_note_text("one\ntwo", max_width_px=500, max_height_px=1, font=font) == []


# Check that layout also wraps long text by width before clipping by height.
def test_layout_note_text_wraps_long_text_by_width():
    font = load_note_font(14)

    lines = layout_note_text(
        "alpha beta gamma delta epsilon zeta eta theta",
        max_width_px=60,
        max_height_px=10000,
        font=font,
    )

    assert len(lines) > 1
    assert all(font.getlength(line) <= 60 for line in lines)


# Signs for "new paragraph", as copied from some web pages, must not break the drawing of a card.
def test_paragraph_signs_can_be_measured():
    from workspace_shell_dpg.text_layout import layout_lines, text_width

    for sign in "\r\x1c\x1d\x1e\x85\u2029":
        assert text_width(f"a{sign}b", 12.0) >= text_width("ab", 12.0)
        assert layout_lines(f"one{sign}two", 100.0, 100.0, 12.0)
