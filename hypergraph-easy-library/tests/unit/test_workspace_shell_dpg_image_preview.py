from pathlib import Path

from PIL import Image

from workspace_shell_dpg.image_preview import (
    cover_uv,
    decode_image_for_card,
    image_fallback_lines,
    is_image_candidate,
)


# Check that supported raster and SVG file paths are recognized as image candidates.
def test_is_image_candidate_for_supported_raster_and_svg():
    assert is_image_candidate("a.png", "file") is True
    assert is_image_candidate("a.JPG", "file") is True
    assert is_image_candidate("a.gif", "file") is True
    assert is_image_candidate("a.webp", "file") is True
    assert is_image_candidate("a.bmp", "file") is True
    assert is_image_candidate("a.svg", "file") is True
    assert is_image_candidate("a.txt", "file") is False
    assert is_image_candidate("a", "file") is False
    assert is_image_candidate("dir.png", "folder") is False
    assert is_image_candidate(None, "file") is False


# Check that decoding a PNG returns flat RGBA pixels with correct dimensions and no error.
def test_decode_png_returns_rgba_and_dimensions(tmp_path):
    image_path = tmp_path / "small.png"
    Image.new("RGBA", (2, 1), (10, 20, 30, 255)).save(image_path)

    rgba, width, height, reason = decode_image_for_card(tmp_path, "small.png", "file")

    assert reason is None
    assert width == 2
    assert height == 1
    assert isinstance(rgba, list)
    assert len(rgba) == width * height * 4


# Check that decoding an animated GIF uses the first frame only.
def test_decode_gif_uses_first_frame(tmp_path):
    image_path = tmp_path / "anim.gif"
    frame1 = Image.new("RGBA", (2, 2), (255, 0, 0, 255))
    frame2 = Image.new("RGBA", (2, 2), (0, 0, 255, 255))
    frame1.save(image_path, save_all=True, append_images=[frame2], duration=100, loop=0)

    rgba, width, height, reason = decode_image_for_card(tmp_path, "anim.gif", "file")

    assert reason is None
    assert width == 2
    assert height == 2
    # The first frame is red, so the first pixel's red channel should be full and blue empty.
    assert rgba[0] == 1.0
    assert rgba[2] == 0.0


# Check that decoding a missing file returns a clear non-crashing fallback reason.
def test_decode_missing_or_unreadable_returns_fallback(tmp_path):
    rgba, width, height, reason = decode_image_for_card(tmp_path, "missing.png", "file")

    assert rgba is None
    assert width is None
    assert height is None
    assert isinstance(reason, str)
    assert "Cannot read" in reason or "read" in reason.lower()


# Check that decoding corrupt or unsupported bytes returns a fallback without raising.
def test_decode_unsupported_or_corrupt_returns_fallback(tmp_path):
    image_path = tmp_path / "broken.png"
    image_path.write_bytes(b"this is not an image")

    rgba, width, height, reason = decode_image_for_card(tmp_path, "broken.png", "file")

    assert rgba is None
    assert width is None
    assert height is None
    assert isinstance(reason, str)
    assert reason


# Check that SVG decoding falls back cleanly when no renderer is available, or succeeds if one is.
def test_decode_svg_without_renderer_returns_fallback(tmp_path):
    svg_path = tmp_path / "icon.svg"
    svg_path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10">'
        '<rect width="10" height="10" fill="red"/></svg>'
    )

    rgba, width, height, reason = decode_image_for_card(tmp_path, "icon.svg", "file")

    # Accept a successful render when an SVG renderer is available in the environment.
    if rgba is not None:
        assert isinstance(rgba, list)
        assert width and width > 0
        assert height and height > 0
        assert len(rgba) == width * height * 4
        assert reason is None
    else:
        # Without a renderer the result must be a clear fallback reason and never crash.
        assert width is None
        assert height is None
        assert isinstance(reason, str)
        assert reason


# Check that a wider image is cropped horizontally to fill the target while keeping full height.
def test_cover_uv_wider_image_crops_horizontally():
    uv = cover_uv(200, 100, 100, 100)

    assert uv is not None
    u0, v0, u1, v1 = uv
    assert v0 == 0
    assert v1 == 1
    assert u0 > 0
    assert u1 < 1


# Check that a taller image is cropped vertically to fill the target while keeping full width.
def test_cover_uv_taller_image_crops_vertically():
    uv = cover_uv(100, 200, 100, 100)

    assert uv is not None
    u0, v0, u1, v1 = uv
    assert u0 == 0
    assert u1 == 1
    assert v0 > 0
    assert v1 < 1


# Check that degenerate image or target sizes return a safe no-result instead of crashing.
def test_cover_uv_degenerate_returns_safe_result():
    assert cover_uv(0, 100, 100, 100) is None
    assert cover_uv(100, 0, 100, 100) is None
    assert cover_uv(100, 100, 0, 100) is None
    assert cover_uv(100, 100, 100, 0) is None
    assert cover_uv(-10, 100, 100, 100) is None


# Check that fallback lines are non-empty and include the given reason text.
def test_image_fallback_lines_includes_reason():
    lines = image_fallback_lines("Decode error")

    assert isinstance(lines, list)
    assert lines
    assert any("Decode error" in line for line in lines)
