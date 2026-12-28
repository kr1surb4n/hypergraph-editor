"""Which tests, fixtures and documents belong to a piece of code."""

import pytest
from hypergraph_library.joined import Joined
from hypergraph_library.python_classes import PythonClasses
from hypergraph_library.python_names import PythonNames

FILES = {
    "shop.py": "class Shop:\n    def sell(self): ...\n    def close(self): ...\n\n\ndef open_shop():\n    return Shop()\n\n\ndef lonely(): ...\n\n\ndef _hidden(): ...\n",
    "tests/conftest.py": "import pytest\nfrom shop import Shop\n\n\n@pytest.fixture\ndef shop():\n    one = Shop()\n    yield one\n",
    "tests/test_shop.py": '''import pytest
import shop as code
from shop import open_shop


@pytest.fixture(name="till")
def make_till(shop):
    return shop


def helper():
    return open_shop()


def test_direct():
    assert code.Shop()


def test_fixture(shop):
    shop.sell()


class TestMore:
    def test_far(self, till): ...

    def test_helper(self):
        helper()


@pytest.mark.parametrize("make", [open_shop])
def test_given(make): ...


def test_nothing(): ...
''',
    "README.md": "# Shop\n\nA Shop is a shop.\n\nUse `Shop.sell()` to sell.\n\n```python\nopen_shop()\n```\n\nSee open_shop and shop.py for more.\n",
    "other.py": "def helper(): ...\ndef lonely(): ...\n",
    "notes.txt": "`lonely` is defined twice.\n\n`lonely` in other.py is this one.\n",
}


# Write the project.
@pytest.fixture
def joined(tmp_path):
    for name, text in FILES.items():
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text(text)
    return Joined(PythonNames(PythonClasses(tmp_path)))


# Say what belongs to something, in short.
def about(joined, *what):
    return [(one.kind, one.name or f"{one.file}:{one.line}") for one in joined.about(*what)]


# Tests are joined when they use the class themselves, or through fixtures.
def test_class(joined):
    assert about(joined, "shop.py", "Shop") == [
        ("tests", "test_direct"), ("tests", "test_fixture"), ("tests", "TestMore.test_far"),
        ("sets up", "shop"), ("sets up", "make_till"), ("describes", "README.md:5"),
    ]  # fmt: skip
    assert [one.direct for one in joined.about("shop.py", "Shop")][:3] == [True, True, False]


# Functions are followed too, through helpers of the tests and through what a test is given.
def test_function(joined):
    assert about(joined, "shop.py", "open_shop") == [("tests", "test_given"), ("tests", "TestMore.test_helper"), ("describes", "README.md:8"), ("describes", "README.md:11")]


# A single method: the type of a fixture is known from what it gives.
def test_method(joined):
    assert about(joined, "shop.py", "Shop.sell") == [("tests", "test_fixture"), ("describes", "README.md:5")]
    assert about(joined, "shop.py", "Shop.close") == []


# A file has all of its names, and its own.
def test_file(joined):
    found = about(joined, "shop.py")
    assert len(found) == len(set(found)) and ("describes", "README.md:11") in found and ("tests", "test_nothing") not in found
    assert joined.untested("shop.py") == ["lonely"]


# A name that several files have needs the name of the file beside it.
def test_twice(joined):
    assert about(joined, "other.py", "lonely") == [("describes", "notes.txt:3")]
    assert about(joined, "shop.py", "lonely") == []


# Changes are seen after a look.
def test_changes(joined, tmp_path):
    assert about(joined, "shop.py", "lonely") == [] and not joined.news()
    (tmp_path / "tests" / "test_new.py").write_text("from shop import lonely\ndef test_it():\n    lonely()\n")
    assert joined.news() and not joined.news()
    assert about(joined, "shop.py", "lonely") == [("tests", "test_it")]
    (tmp_path / "README.md").write_text("Nothing.\n")
    assert joined.news()
    assert not any(kind == "describes" for kind, _name in about(joined, "shop.py", "Shop"))
