"""One session copy of the committed fixture for the whole acceptance tier.

The tier is ordered and weakly isolated on purpose: every test in the tier
works on the same copy of the fixture, so mutations saved by earlier tests
persist and later tests may see them. Run the tier whole, in module order;
never deselect or reorder its tests. Nothing here may touch the committed
fixture itself — write only through the session copy ``live_folder``.
"""

import shutil

import pytest

# One copy of the committed fixture for the whole tier; mutations persist.
@pytest.fixture(scope="session")
def live_folder(tmp_path_factory, fixture_folder):
    dest = tmp_path_factory.mktemp("acceptance") / "fixture_folder"
    # Copy once per session, following the directory but never the symlink targets.
    shutil.copytree(fixture_folder, dest, symlinks=True)
    return dest


# Each scenario reloads the same copy, so it sees what earlier scenarios saved.
@pytest.fixture
def fresh_canvas(live_folder):
    from hypergraph_easy.store import load

    # Load from the shared live copy every time; earlier saves are meant to be seen.
    return load(live_folder)
