"""Small changes of Python classes, written the way UML says them."""

import pytest
from hypergraph_library import NotPossible
from hypergraph_library.python_changes import PythonChanges
from hypergraph_library.python_classes import PythonClasses

CODE = '''class Base: pass


# What is sold.
class Item(Base):
    """Something."""
    # its name
    name: str = "x"  # short

    def show(self, a: "int", b=(1, 2)) -> str:  # says it
        return self.name


class Empty:
    pass


class Shop:
    def __init__(self, item):
        self.item = item
        self.count = 0

    def sell(
        self,
        item: Item,  # what
    ):
        pass
'''


# Write a file and get ready to change it.
@pytest.fixture
def made(tmp_path):
    (tmp_path / "shop.py").write_text(CODE)
    (tmp_path / "far.py").write_text("import os\n\n\nclass Far:\n    pass\n")
    (tmp_path / "use.py").write_text("from shop import Item, Shop\n\n\nclass Use(Shop):\n    pass\n")
    return PythonChanges(PythonClasses(tmp_path))


# Do a change and say what the file is now.
def after(made, edit, name="shop.py"):
    assert not edit.broken
    edit.do()
    return (made.folder / name).read_text()


# Only the part that is different changes; quotes, comments and defaults stay.
def test_change_member(made):
    assert made.shown("shop.py:Item", "name") == "name: str"
    text = after(made, made.change("shop.py:Item", "name", "name: str | None"))
    assert text == CODE.replace("name: str =", "name: str | None =")
    assert made.shown("shop.py:Item", "show") == "show(a: int, b=(1, 2)): str"
    text2 = after(made, made.change("shop.py:Item", "show", "show(a: int, c: Base, b=(1, 2)): bool"))
    assert text2 == text.replace('(self, a: "int", b=(1, 2)) -> str', '(self, a: "int", c: Base, b=(1, 2)) -> bool')
    assert after(made, made.change("shop.py:Item", "show", "show(a: int, c: Base, b=(1, 2))")) == text2.replace(" -> bool", "")


# A type can be given to what had none, and a value too.
def test_change_attribute(made):
    text = after(made, made.change("shop.py:Shop", "count", "count: int"))
    assert "self.count: int = 0" in text
    assert "self.count: int = 5" in after(made, made.change("shop.py:Shop", "count", "count: int = 5"))
    assert "self.count = 5" in after(made, made.change("shop.py:Shop", "count", "count"))


# What cannot be read, would be lost, or is another name is refused.
@pytest.mark.parametrize("member, words", [("sell", "sell(item)"), ("count", "count: ("), ("count", "other: int"), ("sell", "sell"), ("count", "count()"), ("count", "")])
def test_refused(made, member, words):
    with pytest.raises(NotPossible):
        made.change("shop.py:Shop", member, words)
    assert (made.folder / "shop.py").read_text() == CODE


# New members stand where such members stand.
def test_add(made):
    text = after(made, made.add("shop.py:Item", "price: float = 0.0"))
    assert text == CODE.replace('"x"  # short\n', '"x"  # short\n    price: float = 0.0\n')
    text = after(made, made.add("shop.py:Item", "- buy(n: int): bool"))
    assert "        return self.name\n\n    def __buy(self, n: int) -> bool:\n        pass\n\n\nclass Empty" in text
    text = after(made, made.add("shop.py:Empty", "a: int"))
    assert "class Empty:\n    a: int\n\n\nclass Shop" in text
    assert text.startswith("class Base: pass\n")
    assert after(made, made.add("shop.py:Base", "go()")).startswith("class Base:\n    def go(self):\n        pass\n\n\n# What")
    for words in ("a: int", "a()"):
        with pytest.raises(NotPossible):
            made.add("shop.py:Empty", words)


# A member goes with its comments; an empty class keeps a body. What still uses it is said.
def test_delete_member(made):
    edit, uses = made.delete_member("shop.py:Item", "name")
    assert [one.line for one in uses] == [11]
    text = after(made, edit)
    assert text == CODE.replace('    # its name\n    name: str = "x"  # short\n', "")
    edit, _uses = made.delete_member("shop.py:Shop", "count")
    assert after(made, edit) == text.replace("        self.count = 0\n", "")


# A class goes with its comments and its imports.
def test_delete_class(made):
    edit, uses = made.delete_class("shop.py:Item")
    assert [(one.path.name, one.line) for one in uses] == [("shop.py", 25)]
    text = after(made, edit)
    assert text.startswith("class Base: pass\n\n\nclass Empty:") and (made.folder / "use.py").read_text().startswith("from shop import Shop\n")


# A base is written into the head, with its import; and it can go again.
def test_extend(made):
    text = after(made, made.extend("shop.py:Shop", "far.py:Far"))
    assert text == "from far import Far\n\n\n" + CODE.replace("class Shop:", "class Shop(Far):")
    text = after(made, made.extend("shop.py:Item", "far.py:Far"))
    assert "class Item(Base, Far):" in text and text.count("import") == 1
    assert "class Item(Far):" in after(made, made.leave("shop.py:Item", "shop.py:Base"))
    assert "class Item:" in after(made, made.leave("shop.py:Item", "far.py:Far"))


# What Python could not run is refused.
def test_extend_refused(made):
    for one, other, why in (
        ("shop.py:Base", "shop.py:Item", "circle"), ("shop.py:Empty", "shop.py:Shop", "below"),
        ("shop.py:Item", "shop.py:Item", "itself"), ("shop.py:Item", "shop.py:Base", "already"), ("shop.py:Shop", "use.py:Use", "circle"),
        ("shop.py:Empty", "use.py:Use", "imports"),
    ):  # fmt: skip
        with pytest.raises(NotPossible, match=why):
            made.extend(one, other)


# A new class stands at the end of its file.
def test_new_class(made):
    assert after(made, made.new_class("shop.py", "Till")) == CODE + "\n\nclass Till:\n    pass\n"
    assert after(made, made.new_class("shop.py", "Big", "shop.py:Till")).endswith("\n\n\nclass Big(Till):\n    pass\n")
    for name in ("Till", "a b", "class"):
        with pytest.raises(NotPossible):
            made.new_class("shop.py", name)


# Files with Windows line ends and tabs keep them.
def test_other_files(made):
    (made.folder / "w.py").write_bytes(b"class W:\r\n\tx = 1\r\n")
    made.add("w.py:W", "go(): int").do()
    assert (made.folder / "w.py").read_bytes() == b"class W:\r\n\tx = 1\r\n\r\n\tdef go(self) -> int:\r\n\t\tpass\r\n"


# A name that is an attribute and a method at once cannot be said in one line.
def test_both_at_once(made):
    (made.folder / "both.py").write_text("class A:\n    def __init__(self, go):\n        self.go = go\n\n    def go(self): ...\n")
    with pytest.raises(NotPossible, match="at once"):
        made.change("both.py:A", "go", "go: int")
