"""Classes of Python files: what they hold, and how they belong together."""

import os

import pytest
from hypergraph_library.python_classes import PythonClasses

SHOP = '''import enum
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from parts.base import Thing as Base, Other
import parts.base


class Kind(enum.Enum):
    A = 1


@dataclass
class Item(Base):
    name: str
    price: float = 0.0
    kinds: list[Kind] = field(default_factory=list)


class Shop(parts.base.Thing, dict):
    size = 1
    items: "dict[str, Item]"

    def __init__(self, owner: Other | None, *names: str, count=3) -> None:
        self.owner = owner
        self._last = Item("x")
        self.__secret: int = 2
        self.size = 3

    @property
    def full(self) -> bool:
        return True

    @staticmethod
    def make(name, /, *, big: bool = False) -> "Shop": ...

    @classmethod
    async def _load(cls): ...

    class Inner:
        pass


class Plan(ABC):
    @abstractmethod
    def go(self): ...
'''
BASE = "class Thing:\n    pass\n\nclass Other: pass\n"


# Write a small project.
@pytest.fixture
def project(tmp_path):
    (tmp_path / "parts").mkdir()
    (tmp_path / "shop.py").write_text(SHOP)
    (tmp_path / "parts" / "__init__.py").write_text("from .base import Thing\n")
    (tmp_path / "parts" / "base.py").write_text(BASE)
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "x.py").write_text("class X: pass")
    return PythonClasses(tmp_path)


# Give the classes of a source by their names.
def named(project, source):
    return {one.name: one for one in project.of(source)}


# Members are said the way UML does.
def test_members(project):
    shop = named(project, "shop.py")["Shop"]
    assert [one.text for one in shop.fields] == ["+ size", "+ items: dict[str, Item]", "+ owner: Other | None", "# _last: Item", "- __secret: int"]
    assert [one.text for one in shop.methods] == [
        "+ __init__(owner: Other | None, *names: str, count=3)", "+ full(): bool «property»",
        "+ make(name, /, *, big: bool=False): Shop «static»", "# _load() «class»",
    ]  # fmt: skip
    classes = named(project, "shop.py")
    assert list(classes) == ["Kind", "Item", "Shop", "Shop.Inner", "Plan"]
    assert (classes["Kind"].about, classes["Item"].about, classes["Plan"].about, shop.about) == ("enum", "dataclass", "abstract", "")
    assert classes["Plan"].methods[0].text == "+ go() «abstract»"
    assert shop.line == SHOP.split("\n").index("class Shop(parts.base.Thing, dict):") + 1


# Bases and types lead to the classes they mean, through imports and other names.
def test_belonging(project):
    classes = {one.id: one for one in project.of(".")}
    assert set(classes) == {f"shop.py:{name}" for name in ("Kind", "Item", "Shop", "Shop.Inner", "Plan")} | {"parts/base.py:Thing", "parts/base.py:Other"}
    shop, item = classes["shop.py:Shop"], classes["shop.py:Item"]
    assert (shop.extends, shop.outside) == (("parts/base.py:Thing",), ("dict",))
    assert item.extends == ("parts/base.py:Thing",)
    assert shop.holds == (("items", "shop.py:Item"), ("owner", "parts/base.py:Other"), ("_last", "shop.py:Item"))
    assert item.holds == (("kinds", "shop.py:Kind"),)


# A name that a package only passes on leads to the real class; relative imports and circles are no trouble.
def test_passed_on(tmp_path):
    (tmp_path / "src" / "pack").mkdir(parents=True)
    for name, text in {
        "__init__": "from .a import A\nfrom .loop import B\n", "a": "class A: pass\n", "loop": "from . import B\n",
        "use": "from pack import A, B\nfrom . import a\nclass C(A, a.A, B): pass\n",
    }.items():  # fmt: skip
        (tmp_path / "src" / "pack" / f"{name}.py").write_text(text)
    use = {one.id: one for one in PythonClasses(tmp_path).of("src")}["src/pack/use.py:C"]
    assert use.extends == ("src/pack/a.py:A",) and use.outside == ("B",)


# While a file is broken the last classes stay; a file that is gone has none.
def test_broken(project, tmp_path):
    assert len(project.of("shop.py")) == 5
    (tmp_path / "shop.py").write_text(SHOP + "\nclass (")
    assert project.news()
    assert len(project.of("shop.py")) == 5 and "shop.py" in project.broken
    (tmp_path / "shop.py").unlink()
    assert project.news()
    assert project.of("shop.py") == []


# What did not change is not read again.
def test_news(project, tmp_path):
    project.of(".")
    assert not project.news()
    path = tmp_path / "new.py"
    path.write_text("class New: pass\n")
    assert project.news()
    assert "new.py:New" in {one.id for one in project.of(".")} and not project.news()
    os.utime(path, ns=(1, 1))
    assert project.news()


# A folder that is a package itself may be opened too; its files import each other with its own name.
def test_inside_a_package(tmp_path):
    pack = tmp_path / "pack"
    (pack / "sub").mkdir(parents=True)
    for name, text in {"__init__": "", "base": "class A: pass\n", "sub/__init__": "", "sub/use": "from pack.base import A\nimport pack.base\nclass B(A): pass\nclass C(pack.base.A): pass\n"}.items():
        (pack / f"{name}.py").write_text(text)
    found = {one.name: one for one in PythonClasses(pack).of(".")}
    assert found["B"].extends == found["C"].extends == ("base.py:A",)


# What a package builder left behind is not the project.
def test_left_behind(tmp_path):
    (tmp_path / "x.egg-info").mkdir()
    (tmp_path / "x.egg-info" / "a.py").write_text("class A: pass\n")
    assert PythonClasses(tmp_path).of(".") == []
