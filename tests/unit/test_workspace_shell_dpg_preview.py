from pathlib import Path

from workspace_shell_dpg.preview import cached_preview_lines_for_card, preview_cache_key, preview_lines_for_card


# Check that a folder card gets a folder fallback instead of a file read.
def test_preview_lines_folder_returns_folder_fallback(tmp_path: Path) -> None:
    folder = tmp_path / "docs"
    folder.mkdir()

    lines = preview_lines_for_card(tmp_path, "docs", "folder")

    text = "\n".join(lines)
    assert any("Folder:" in line for line in lines)
    assert any("no text preview" in line for line in lines)


# Check that a JSON file is treated as text and its content is shown.
def test_preview_lines_json_file_renders_text(tmp_path: Path) -> None:
    (tmp_path / "data.json").write_text('{"hello": "world"}\n', encoding="utf-8")

    lines = preview_lines_for_card(tmp_path, "data.json", "file")

    assert any("hello" in line for line in lines)
    assert "… (truncated)" not in lines


# Check that unknown MIME UTF-8 text without NUL bytes is shown as text.
def test_preview_lines_unknown_mime_utf8_without_nul_renders_text(tmp_path: Path) -> None:
    (tmp_path / "notes").write_text("plain utf8 text\nsecond line\n", encoding="utf-8")

    lines = preview_lines_for_card(tmp_path, "notes", "file")

    assert lines[0] == "plain utf8 text"
    assert "second line" in lines


# Check that binary content with a NUL byte returns a fallback instead of garbled text.
def test_preview_lines_binary_file_with_nul_returns_fallback(tmp_path: Path) -> None:
    (tmp_path / "blob.bin").write_bytes(b"abc\x00def\xff\xfe")

    lines = preview_lines_for_card(tmp_path, "blob.bin", "file")

    joined = "\n".join(lines)
    assert "abc" not in joined or "Cannot read file" in joined or "no text preview" in joined.lower() or "binary" in joined.lower() or "non-text" in joined.lower()
    # A binary fallback must not expose the raw NUL-bearing body as normal text lines.
    assert lines != ["abc\x00def\ufffd\ufffd"]


# Check that text longer than the line cap is cut and marked as truncated.
def test_preview_lines_truncates_by_line_count(tmp_path: Path) -> None:
    content = "\n".join(f"line {i}" for i in range(250)) + "\n"
    (tmp_path / "many.txt").write_text(content, encoding="utf-8")

    lines = preview_lines_for_card(tmp_path, "many.txt", "file")

    assert "… (truncated)" in lines
    assert lines[-1] == "… (truncated)"
    # At most the capped number of content lines plus the truncation marker.
    assert len(lines) <= 201


# Check that text larger than the byte cap is cut and marked as truncated.
def test_preview_lines_truncates_by_byte_limit(tmp_path: Path) -> None:
    # One long line that exceeds the byte cap without creating many newlines.
    (tmp_path / "big.txt").write_text("a" * 20000, encoding="utf-8")

    lines = preview_lines_for_card(tmp_path, "big.txt", "file")

    assert "… (truncated)" in lines


# Check that a missing or unreadable file returns a clear cannot-read fallback.
def test_preview_lines_missing_or_unreadable_returns_cannot_read_fallback(tmp_path: Path) -> None:
    lines = preview_lines_for_card(tmp_path, "missing.txt", "file")

    assert any("Cannot read file" in line for line in lines)


# Check that the cache key changes when the file size or modification time changes.
def test_preview_cache_key_changes_on_file_change(tmp_path: Path) -> None:
    path = tmp_path / "note.txt"
    path.write_text("one", encoding="utf-8")
    first = preview_cache_key(tmp_path, "note.txt")
    path.write_text("one two three", encoding="utf-8")
    second = preview_cache_key(tmp_path, "note.txt")

    assert first != second


# Check that cached preview lines are reused until the file identity changes.
def test_cached_preview_lines_for_card_reuses_and_invalidates(tmp_path: Path) -> None:
    cache: dict = {}
    path = tmp_path / "note.txt"
    path.write_text("hello", encoding="utf-8")

    first = cached_preview_lines_for_card(cache, tmp_path, "note.txt", "file")
    # Replace the cache entry to prove the cached value is returned without rereading.
    cache[preview_cache_key(tmp_path, "note.txt")] = ["cached"]
    second = cached_preview_lines_for_card(cache, tmp_path, "note.txt", "file")
    path.write_text("hello world", encoding="utf-8")
    third = cached_preview_lines_for_card(cache, tmp_path, "note.txt", "file")

    assert any("hello" in line for line in first)
    assert second == ["cached"]
    assert any("hello world" in line for line in third)
