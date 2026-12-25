"""Shared pieces for the tests that drive the real window."""

import shutil

import pytest
from PIL import Image

from harness import ShellWindow, VirtualScreen


# Mark every test in this folder as a window test and skip it when the tools are missing.
def pytest_collection_modifyitems(items):
    missing = [tool for tool in ("Xvfb", "xdotool") if shutil.which(tool) is None]
    for item in items:
        if "tests/gui" in str(item.path):
            item.add_marker(pytest.mark.gui)
            if missing:
                item.add_marker(pytest.mark.skip(reason=f"needs {', '.join(missing)}"))


# One private screen serves the whole run; windows come and go on it.
@pytest.fixture(scope="session")
def screen():
    screen = VirtualScreen()
    yield screen
    screen.close()


# A small folder with one of everything. Cards land on a grid: columns at 50, 270, 490, rows at 50, 150.
@pytest.fixture
def world(tmp_path):
    folder = tmp_path / "world"
    (folder / "other").mkdir(parents=True)
    (folder / "other" / "inner.txt").write_text("hello from the other folder\n")
    (folder / "alpha.txt").write_text("alpha text\n")
    (folder / "beta.md").write_text("# Beta\n\nsome words\n")
    Image.new("RGB", (60, 40), (200, 30, 30)).save(folder / "red.png")
    return folder


# Open the shell on the small folder and insist it closes without a hidden error.
@pytest.fixture
def shell(screen, world):
    window = ShellWindow(screen, world)
    yield window
    window.close()
