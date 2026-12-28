"""Names of Python classes and their members: found where they are meant, and renamed there only."""

import pytest
from hypergraph_library import NotPossible
from hypergraph_library.python_classes import PythonClasses
from hypergraph_library.python_names import PythonNames

SHOP = '''"""A Shop sells."""
import other, dataclasses
from base import Thing

@dataclasses.dataclass
class Item(Thing):
    name: str = "name"

    def show(self):
        return self.name


class Shop:
    first: "Item | None"

    def __init__(self, item: Item, thing):
        self.first = item
        self.é = item.name, thing.name  # an Item

    @property
    def size(self):
        return 1

    @size.setter
    def size(self, value):
        self.first.name = value


def Item2(Shop):
    return Shop


def make():
    one = Item(name="x")
    return one.name, other.Other().name, one.show()
'''
FILES = {
    "shop.py": SHOP,
    "base.py": "class Thing:\n    def show(self): ...\n",
    "other.py": "class Other:\n    name = 1\n",
    "use.py": "import shop\nfrom shop import Item as I, Shop\n__all__ = ['Shop']\nx: shop.Item = I(name='')\nx.name\ny = [Shop for Shop in range(3)]\nz = Shop\n",
}


# Write the files and get to know their names.
@pytest.fixture
def names(tmp_path):
    for name, text in FILES.items():
        (tmp_path / name).write_text(text)
    return PythonNames(PythonClasses(tmp_path))


# Show the sure and the unsure places of a name as "file:line".
def places(found, sure):
    return [f"{one.path.name}:{one.line}" for one in found if one.sure is sure]


# Rename in the sure places and give the new texts.
def renamed(names, tmp_path, name, new):
    names.rename(name, new, [one for one in names.find(name) if one.sure]).do()
    return {path.name: path.read_text() for path in tmp_path.glob("*.py")}


# A class is followed through imports, other names and texts that are types. The same word elsewhere is left alone.
def test_class(names, tmp_path):
    item = names.of_class("shop.py:Item")
    texts = renamed(names, tmp_path, item, "Good")
    assert texts["shop.py"] == SHOP.replace("class Item(", "class Good(").replace('"Item | None"', '"Good | None"').replace("item: Item", "item: Good").replace("= Item(", "= Good(")
    assert texts["use.py"] == FILES["use.py"].replace("import Item as I", "import Good as I").replace("shop.Item", "shop.Good")
    assert item.shown == "Item"


# A name that a loop or a parameter takes for itself is another one; words in texts are unsure.
def test_hidden(names, tmp_path):
    found = names.find(names.of_class("shop.py:Shop"))
    assert places(found, True) == ["shop.py:13", "use.py:2", "use.py:3", "use.py:7"]
    assert places(found, False) == ["shop.py:1"]


# An attribute is changed on every object that surely is of this class.
def test_member(names, tmp_path):
    name = names.of_member("shop.py:Item", "name")
    found = names.find(name)
    assert places(found, False) == ["shop.py:7", "shop.py:18"]
    texts = renamed(names, tmp_path, name, "title")
    wanted = SHOP.replace("    name: str", "    title: str").replace("self.name", "self.title").replace("item.name", "item.title").replace("first.name", "first.title").replace("(name=", "(title=").replace("one.name", "one.title")
    assert texts["shop.py"] == wanted
    assert "I(title='')\nx.title" in texts["use.py"] and texts["other.py"] == FILES["other.py"]


# A method belongs to all classes of a family.
def test_family(names, tmp_path):
    texts = renamed(names, tmp_path, names.of_member("shop.py:Item", "show"), "tell")
    assert "def tell" in texts["base.py"] and "def tell" in texts["shop.py"] and "one.tell()" in texts["shop.py"]


# A property is one name with all its parts.
def test_property(names, tmp_path):
    texts = renamed(names, tmp_path, names.of_member("shop.py:Shop", "size"), "count")
    assert "size" not in texts["shop.py"] and texts["shop.py"].count("count") == 3


# What speaks against a name is said.
def test_problems(names):
    name = names.of_member("shop.py:Item", "name")
    assert "show" in names.about_new(name, "show") and names.about_new(name, "fine") == ""
    assert names.about_new(name, "class") and names.about_new(name, "a b")
    assert "Shop" in names.about_new(names.of_class("shop.py:Item"), "Shop")
    with pytest.raises(NotPossible):
        names.rename(name, "a b", names.find(name))
    with pytest.raises(NotPossible):
        names.of_member("shop.py:Shop", "__init__")


# Files that only describe types are Python too.
def test_type_files(tmp_path):
    (tmp_path / "a.pyi").write_text("class A: ...\ndef f(a: A) -> A: ...\n")
    names = PythonNames(PythonClasses(tmp_path))
    assert len(names.find(names.of_class("a.pyi:A"))) == 3
