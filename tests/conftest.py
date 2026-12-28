"""Rules for every test, with and without a window."""

import pytest


# No test may ever reach the real trash, the home folder or the other windows of the person running it.
@pytest.fixture(autouse=True)
def own_trash(tmp_path_factory, monkeypatch):
    place = tmp_path_factory.mktemp("data")
    monkeypatch.setenv("XDG_DATA_HOME", str(place))
    for name, folder in (("HOME", "home"), ("XDG_RUNTIME_DIR", "run")):
        (place / folder).mkdir()
        monkeypatch.setenv(name, str(place / folder))
    return place / "Trash"
