"""The pages that visitors see first lead nowhere wrong."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]


# Every file a page links to or shows is there.
@pytest.mark.parametrize("page", ["README.md", "docs/pictures/making/README.md"])
def test_links_and_pictures(page):
    path = ROOT / page
    targets = [found.split("#")[0] for found in re.findall(r"\]\(([^)]+)\)", path.read_text()) if "://" not in found]
    assert targets
    assert [target for target in targets if not (path.parent / target).exists()] == []


# Every picture from the making is on its page.
def test_no_picture_is_left_out():
    folder = ROOT / "docs/pictures/making"
    page = (folder / "README.md").read_text()
    assert [picture.name for picture in folder.glob("*.png") if f"({picture.name})" not in page] == []
