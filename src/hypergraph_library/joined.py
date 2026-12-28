# Finds what belongs to a piece of Python code: the tests that use it, the fixtures that prepare it, the documents that speak of it.

from __future__ import annotations

import ast
import os
import re
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from hypergraph_library.model import NotPossible
from hypergraph_library.python_classes import MOST_BYTES, PythonClasses, _dotted, _stamp, is_skipped
from hypergraph_library.python_names import PythonFile, PythonName, PythonNames, Scope, _Finder
from hypergraph_library.texts import decode_all

# So many documents are read, and these are documents.
MOST_DOCUMENTS = 500
DOCUMENTS = (".md", ".markdown", ".txt")

_FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
_ORDER = {"tests": 0, "sets up": 1, "describes": 2}


@dataclass(frozen=True)
class Join:
    # Something that belongs to code: a test, a fixture, or a place in a document.
    kind: str
    file: str
    # The name of the function; a place in a document has none.
    name: str
    start: int
    line: int
    # Whether it uses the code itself, and not through something else.
    direct: bool = True


@dataclass
class _Unit:
    # One function of a test file, and what it uses.
    file: str
    name: str
    start: int
    line: int
    fixture: str | None = None
    test: bool = False
    # Code of the project, and other functions of the tests.
    uses: set[str] = field(default_factory=set)
    # What pytest hands over by name.
    asks: list[str] = field(default_factory=list)


# Say whether a file has tests or prepares them.
def is_test_file(name: str) -> bool:
    last = name.rpartition("/")[2]
    return last == "conftest.py" or re.fullmatch(r"test_.*\.py|.*_test\.py", last) is not None


# Say under which name a function is a fixture, or None.
def _fixture_name(node: ast.AST) -> str | None:
    for one in node.decorator_list:
        call = one if isinstance(one, ast.Call) else None
        if (_dotted(call.func if call else one) or "").rpartition(".")[2] == "fixture":
            given = next((word.value.value for word in call.keywords if word.arg == "name" and isinstance(word.value, ast.Constant)), None) if call else None
            return given or node.name
    return None


class _Reader(_Finder):
    # Says what the names in a test file mean, also for what a fixture hands over.
    def __init__(self, names: PythonNames, read: PythonFile, joined: Joined):
        super().__init__(names, read, PythonName("", ()))
        self.joined = joined

    # Say which class or function of the project a name with points means, with a member behind it.
    def means(self, dotted: str, scope: Scope) -> str | None:
        first = dotted.partition(".")[0]
        knows = scope.knows(first)
        if knows is None or (knows.names[first] == "other" and not isinstance(knows.node, ast.Module)):
            return None
        parts = dotted.split(".")
        for number in range(len(parts), 0, -1):
            found = self.classes.definition(self.read.file, ".".join(parts[:number]), knows.called)
            if found is not None:
                return ".".join([found, *parts[number:]])
        return None

    # Say of which classes a value can be. What a fixture hands over is known from the fixture.
    def _type_of(self, node: ast.expr, scope: Scope, steps: int = 6) -> set[str] | None:
        if isinstance(node, ast.Name) and steps:
            knows = scope.knows(node.id)
            if knows is not None and isinstance(knows.node, _FUNCTIONS) and knows.types.get(node.id) is None and any(one.arg == node.id for one in knows.node.args.args):
                made = self.joined._fixture_type(self.read.file, _called(knows), node.id, steps - 1)
                if made is not None:
                    return made
        return super()._type_of(node, scope, steps)


# Give the name of the function of a scope, with its class in front.
def _called(scope: Scope) -> str:
    outer = scope.outer.called if scope.outer is not None else ""
    return f"{outer}.{scope.node.name}".lstrip(".")


class Joined:
    # Knows what belongs to the code in a folder. Like the classes it looks at the disk only when it is asked for news.
    def __init__(self, names: PythonNames):
        self.names, self.classes, self.folder = names, names.classes, names.folder
        # It counts up with every change that a look found.
        self.version = 0
        self._seen: tuple | None = None
        self._ready = False
        self._every: set[str] = set()
        self._units: dict[str, _Unit] = {}
        self._readers: dict[str, _Reader] = {}
        # Which functions are the fixtures of a file with a name, and what fixtures hand over.
        self._fixtures: dict[tuple[str, str], list[str]] = {}
        self._types: dict[str, set[str] | None] = {}
        # Every join, by the id of what it belongs to.
        self._joins: dict[str, dict[tuple, Join]] = {}
        self._documents: dict[str, tuple[object, list[tuple[int, int, str]]]] = {}

    # ---- looking ----

    # List all documents, as paths seen from the folder.
    def _list(self) -> list[str]:
        found: list[str] = []
        for folder, inside, names in os.walk(self.folder):
            inside[:] = sorted(name for name in inside if not is_skipped(name))
            found += [Path(os.path.relpath(os.path.join(folder, name), self.folder)).as_posix() for name in sorted(names) if name.lower().endswith(DOCUMENTS) and not name.startswith(".")]
            if len(found) >= MOST_DOCUMENTS:
                return found[:MOST_DOCUMENTS]
        return found

    # Look at the disk. Say whether something came, went or changed; the same news is told only once.
    def news(self) -> bool:
        self.classes.news()
        documents = self._list()
        now = (self.classes.version, documents, [_stamp(self.folder / name) for name in documents])
        if now == self._seen:
            return False
        first, self._seen, self._ready = self._seen is None, now, False
        self.version += not first
        return not first

    # Work everything out, once after every change.
    def _get_ready(self) -> None:
        if self._seen is None:
            self.news()
        if self._ready:
            return
        self._ready = True
        self._units, self._readers, self._joins = {}, {}, defaultdict(dict)
        self._fixtures, self._types = defaultdict(list), {}
        self._every = set(self.classes.files())
        for file in self.classes.files():
            if is_test_file(file):
                self._read_tests(file)
        for name, unit in self._units.items():
            if unit.test or unit.fixture is not None:
                self._join_unit(name, unit)
        self._read_documents()

    # ---- tests ----

    # Take in the functions of a test file and what each of them uses.
    def _read_tests(self, file: str) -> None:
        if file in self._readers:
            return
        try:
            read = self.names.file(file)
        except NotPossible:
            return
        reader = self._readers[file] = _Reader(self.names, read, self)
        units: dict[ast.AST, _Unit] = {}
        for node, scope in read.scopes.items():
            # Functions at the top and in classes at the top; what is inside of them belongs to them.
            if not isinstance(node, _FUNCTIONS) or not (isinstance(scope.outer.node, ast.Module) or scope.outer.called):
                continue
            name = _called(scope)
            unit = units[node] = _Unit(file, name, read.span(node)[0], node.lineno, _fixture_name(node))
            unit.test = unit.fixture is None and node.name.startswith("test") and not file.endswith("conftest.py")
            unit.asks = [one.arg for one in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs) if one.arg != "self"]
            self._units[f"{file}:{name}"] = unit
            if unit.fixture is not None:
                self._fixtures[(file, unit.fixture)].append(f"{file}:{name}")
        # What stands in front of a function, such as the values it is given, belongs to it too.
        fronts = {id(part): unit for node, unit in units.items() for one in node.decorator_list for part in ast.walk(one)}
        for node, scope in read.nodes:
            unit = fronts.get(id(node)) or self._unit_around(units, scope)
            if unit is None:
                continue
            if isinstance(node, ast.Call) and (_dotted(node.func) or "").endswith("usefixtures"):
                unit.asks += [one.value for one in node.args if isinstance(one, ast.Constant) and isinstance(one.value, str)]
            if isinstance(node, (ast.Name, ast.Attribute)) and isinstance(node.ctx, ast.Load):
                unit.uses |= self._used(reader, node, scope)

    # Find the function in which something stands.
    def _unit_around(self, units: dict[ast.AST, _Unit], scope: Scope | None) -> _Unit | None:
        while scope is not None:
            if scope.node in units:
                return units[scope.node]
            scope = scope.outer
        return None

    # Say what of the project a name or an attribute means.
    def _used(self, reader: _Reader, node: ast.Name | ast.Attribute, scope: Scope) -> set[str]:
        dotted = _dotted(node)
        found = reader.means(dotted, scope) if dotted is not None else None
        if found is not None:
            return {found}
        if isinstance(node, ast.Attribute):
            return {f"{one}.{node.attr}" for one in reader._type_of(node.value, scope) or ()}
        return set()

    # Find the fixture that pytest takes for a name: from the class, the file, or the nearest "conftest.py".
    def _fixture(self, file: str, name: str, not_this: str = "") -> str | None:
        folder = file.rpartition("/")[0]
        places = [file]
        while True:
            places.append(f"{folder}/conftest.py".lstrip("/"))
            if not folder:
                break
            folder = folder.rpartition("/")[0]
        for place in places:
            if place not in self._readers and place in self._every:
                self._read_tests(place)
            for id in self._fixtures.get((place, name), ()):
                # A fixture that asks for its own name means the one further out.
                if id != not_this:
                    return id
        return None

    # Say of which classes the thing is that a fixture hands over.
    def _fixture_type(self, file: str, asker: str, name: str, steps: int) -> set[str] | None:
        id = self._fixture(file, name, f"{file}:{asker}") if steps > 0 else None
        if id is None:
            return None
        if id in self._types:
            return self._types[id]
        unit = self._units[id]
        reader = self._readers[unit.file]
        # Fixtures that ask for each other in a circle have no type.
        self._types[id] = None
        for node, scope in reader.read.nodes:
            if isinstance(node, (ast.Return, ast.Yield)) and node.value is not None and isinstance(scope.node, _FUNCTIONS) and _called(scope) == unit.name:
                self._types[id] = reader._type_of(node.value, scope, steps)
                break
        return self._types[id]

    # Join a test or a fixture to all code that it uses, itself or through others of the tests.
    def _join_unit(self, name: str, unit: _Unit) -> None:
        seen, near = {name}, [name]
        direct = True
        while near:
            further: list[str] = []
            for one in near:
                now = self._units[one]
                for used in sorted(now.uses):
                    if used in self._units:
                        further.append(used)
                    elif not is_test_file(used.partition(":")[0]):
                        self._add(used, Join("sets up" if unit.fixture is not None else "tests", unit.file, unit.name, unit.start, unit.line, direct))
                further += [found for ask in now.asks if (found := self._fixture(now.file, ask, one)) is not None]
            near = [one for one in dict.fromkeys(further) if one not in seen]
            seen.update(near)
            direct = False

    # Keep a join, for the thing itself and for what it is a part of. The closer one counts.
    def _add(self, id: str, join: Join) -> None:
        file, _sign, name = id.rpartition(":")
        parts = name.split(".")
        for number in range(len(parts) + 1):
            key = f"{file}:{'.'.join(parts[:number])}"
            place = (join.kind, join.file, join.name, join.start)
            known = self._joins[key].get(place)
            if known is None or (join.direct and not known.direct):
                self._joins[key][place] = join

    # ---- documents ----

    # Find the names of the code in all documents.
    def _read_documents(self) -> None:
        known, files = self._known()
        self._documents = {name: about for name, about in self._documents.items() if name in self._seen[1]}
        for name, stamp in zip(self._seen[1], self._seen[2]):
            if name not in self._documents or self._documents[name][0] != stamp:
                self._documents[name] = (stamp, list(self._paragraphs(name)))
            for start, line, words in self._documents[name][1]:
                spoken = list(_spoken(words))
                paths = {found for word in spoken for found in self._files_meant(word, files)}
                for path in paths:
                    self._add(f"{path}:", Join("describes", name, "", start, line))
                for word in spoken:
                    for id in self._meant(word, known, paths):
                        self._add(id, Join("describes", name, "", start, line))

    # Take a document apart into paragraphs, as (start, line, words). Code between fences is one of them.
    def _paragraphs(self, name: str) -> Iterator[tuple[int, int, str]]:
        try:
            if (self.folder / name).stat().st_size > MOST_BYTES:
                return
            text = decode_all((self.folder / name).read_bytes())[0]
        except (OSError, ValueError):
            return
        lines, start, begun, fence = 1, 0, None, False
        number = 0
        for number, line in enumerate(text.splitlines(keepends=True), 1):
            is_fence = line.lstrip().startswith(("```", "~~~"))
            if begun is not None and ((not line.strip() and not fence) or (is_fence and not fence)):
                yield begun, lines, text[begun:start]
                begun = None
            if begun is None and line.strip():
                begun, lines = start, number
            start += len(line)
            if is_fence:
                if fence:
                    # What stands between fences is code, and its first line with a name is the place.
                    yield begun, lines + 1, text[begun:start]
                    begun = None
                fence = not fence
        if begun is not None:
            yield begun, lines, text[begun:]

    # List all names that documents may speak of, each with what it can mean, and all files by their last names.
    def _known(self) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
        known, files = defaultdict(list), defaultdict(list)
        for file in self.classes.files():
            files[file.rpartition("/")[2]].append(file)
            if not is_test_file(file):
                for name in self.classes.names(file):
                    known[name.rpartition(".")[2]].append(f"{file}:{name}")
        return known, files

    # Say which files a word means. A path has to fit at its end.
    def _files_meant(self, word: str, files: dict[str, list[str]]) -> list[str]:
        if not word.endswith(".py"):
            return []
        word = word.removeprefix("./")
        found = [file for file in files.get(word.rpartition("/")[2], ()) if file == word or file.endswith(f"/{word}")]
        return found if len(found) == 1 or word in found else []

    # Say what a word means, when only one thing fits.
    def _meant(self, word: str, known: dict[str, list[str]], paths: set[str]) -> list[str]:
        parts = word.removesuffix("()").split(".")
        # "module.Shop.sell" may speak of the class or of its method, so the longest part that is known counts.
        for number, part in enumerate(parts):
            fitting = known.get(part, [])
            if number and fitting:
                fitting = [one for one in fitting if one.rpartition(":")[0].rpartition(".")[0].endswith("/".join(parts[:number]))] or []
            if len(fitting) > 1:
                fitting = [one for one in fitting if one.rpartition(":")[0] in paths]
            if len(fitting) == 1:
                return [".".join([fitting[0], *parts[number + 1 :]])]
        return []

    # ---- answers ----

    # List what belongs to a file, or to a class, function or method of it. Tests come first, those that use it themselves in front.
    def about(self, file: str, name: str = "") -> list[Join]:
        self._get_ready()
        found = self._joins.get(f"{file}:{name}", {}).values()
        return sorted(found, key=lambda one: (_ORDER[one.kind], not one.direct, one.file, one.line))

    # List the classes and functions of a file that no test uses. Names that begin with a line are nobody else's business.
    def untested(self, file: str) -> list[str]:
        self._get_ready()
        # Where nobody writes tests, this says nothing.
        if not any(unit.test for unit in self._units.values()):
            return []
        return [name for name in self.classes.names(file) if "." not in name and not name.startswith("_") and not any(one.kind == "tests" for one in self.about(file, name))]


# List the words of a paragraph that can be names of code: all in backticks and code, elsewhere only those that are no ordinary words.
def _spoken(words: str) -> Iterator[str]:
    code = words if words.lstrip().startswith(("```", "~~~")) else " ".join(re.findall(r"`([^`]+)`", words))
    found = dict.fromkeys(re.findall(r"[\w./-]*\w(?:\(\))?", code))
    found |= dict.fromkeys(one for one in re.findall(r"[\w./-]*\w", words) if one.endswith(".py") or re.search(r"[a-z\d][A-Z]|\w_\w", one))
    yield from (one.lstrip("./") if one.startswith("..") else one for one in found)
