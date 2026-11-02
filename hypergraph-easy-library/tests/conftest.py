"""A shared path to the committed fixture folder every test can ask for."""

from pathlib import Path

import pytest

# The fixture folder lives next to the tests that talk about it.
FIXTURE = Path(__file__).parent / "fixture_folder"

# Register the accessor as a session fixture so tests can take it as a parameter.
@pytest.fixture(scope="session")
def fixture_folder():
    return FIXTURE
