# Reads the classes of Python files: their attributes and methods, what they extend and what they hold.
# Nothing is run or imported; only the text of the files counts.

from __future__ import annotations

import ast
import copy
import os
import warnings
from collections import defaultdict
from collections.abc import Hashable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

# So many files are read for one project, and so big they may be.
MOST_FILES = 500
MOST_BYTES = 1_000_000

# These folders hold what others wrote or what programs made.
SKIPPED = {"node_modules", "__pycache__", "site-packages", "venv", "env", "build", "dist"}

# A name that is passed on from file to file is followed so far.
MOST_STEPS = 12

_ENUMS = {"Enum", "IntEnum", "StrEnum", "Flag", "IntFlag"}
_ABSTRACT = {"ABC", "ABCMeta", "Protocol"}


@dataclass(frozen=True)
class Member:
    # An attribute or a method: its name, how UML writes it, and its line.
    name: str
    text: str
    line: int


@dataclass(frozen=True)
class ClassInfo:
    # A class as its file describes it. The name of an inner class has the outer ones in front.
    id: str
    file: str
    name: str
    line: int
    end: int
    # What sort of class it is: enum, dataclass, abstract, interface, or nothing special.
    about: str
    # The classes of the project that it extends, and the names of all others.
    extends: tuple[str, ...]
    outside: tuple[str, ...]
    fields: tuple[Member, ...]
    methods: tuple[Member, ...]
    # Which attribute has which class of the project as its type.
    holds: tuple[tuple[str, str], ...]
    # The classes of the project that its functions take or give, where functions stand outside of classes.
    uses: tuple[str, ...] = ()


@dataclass
class _File:
    # What one file says: its classes, each with the names in which it is defined, and what its imported names mean.
    classes: dict[str, ast.ClassDef] = field(default_factory=dict)
    # The functions at the top of the file.
    functions: dict[str, int] = field(default_factory=dict)
    # An imported name leads to (steps up, module, name in it); without a name it is the module itself.
    imports: dict[str, tuple[int, str, str]] = field(default_factory=dict)
    # Modules from which everything is taken, as (steps up, module).
    stars: list[tuple[int, str]] = field(default_factory=list)


# ---- one file ----


# Go through statements, also those in conditions, but not into functions.
def _statements(body: list[ast.stmt]) -> Iterator[ast.stmt]:
    for one in body:
        yield one
        if isinstance(one, (ast.If, ast.Try, ast.With)):
            for part in ("body", "orelse", "finalbody"):
                yield from _statements(getattr(one, part, []))
            for handler in getattr(one, "handlers", []):
                yield from _statements(handler.body)


# Read the classes and imports of a text.
def _read(text: str) -> _File:
    with warnings.catch_warnings():
        # Old files warn about their strings, and that is not our business.
        warnings.simplefilter("ignore")
        tree = ast.parse(text)
    found = _File()

    # Take in classes and the classes in them.
    def add(body: list[ast.stmt], outer: str) -> None:
        for one in _statements(body):
            if isinstance(one, ast.ClassDef):
                found.classes[outer + one.name] = one
                add(one.body, f"{outer}{one.name}.")

    add(tree.body, "")
    found.functions = {one.name: one.lineno for one in _statements(tree.body) if isinstance(one, (ast.FunctionDef, ast.AsyncFunctionDef))}
    for one in ast.walk(tree):
        if isinstance(one, ast.Import):
            for name in one.names:
                # "import a.b" makes the name "a" known, and the rest is found behind it.
                known, module = (name.asname, name.name) if name.asname else (name.name.partition(".")[0],) * 2
                found.imports.setdefault(known, (0, module, ""))
        elif isinstance(one, ast.ImportFrom):
            for name in one.names:
                if name.name == "*":
                    found.stars.append((one.level, one.module or ""))
                else:
                    found.imports.setdefault(name.asname or name.name, (one.level, one.module or "", name.name))
    return found


# Write "a.b.c" for a name with points, or None for anything else.
def _dotted(node: ast.AST) -> str | None:
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    return ".".join([node.id, *reversed(parts)]) if isinstance(node, ast.Name) else None


class _Unquoted(ast.NodeTransformer):
    # Reads types that are written as strings.
    # Replace a string by what it says.
    def visit_Constant(self, node: ast.Constant) -> ast.AST:
        if isinstance(node.value, str):
            try:
                return ast.parse(node.value, mode="eval").body
            except (SyntaxError, ValueError):
                pass
        return node


# Read a type, also when it is written as a string. In "Literal" strings stay strings.
def _type(node: ast.expr | None) -> ast.expr | None:
    if node is None or any((_dotted(one) or "").endswith("Literal") for one in ast.walk(node)):
        return node
    return _Unquoted().visit(copy.deepcopy(node))


# Write a type in one line.
def _said(node: ast.expr | None) -> str:
    return " ".join(ast.unparse(node).split()) if node is not None else ""


# Say with a sign who may use a name.
def _sign(name: str) -> str:
    if name.startswith("__") and name.endswith("__"):
        return "+"
    return "-" if name.startswith("__") else "#" if name.startswith("_") else "+"


# List the names that stand in a type, the longest form of each.
def _names(node: ast.expr | None) -> Iterator[str]:
    if node is None:
        return
    dotted = _dotted(node)
    if dotted is not None:
        yield dotted
        return
    for child in ast.iter_child_nodes(node):
        yield from _names(child)


# Say how a method was marked: static, class, property, abstract.
def _marks(node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    names = [(_dotted(one.func if isinstance(one, ast.Call) else one) or "").rpartition(".")[2] for one in node.decorator_list]
    known = {"staticmethod": "static", "classmethod": "class", "property": "property", "cached_property": "property", "abstractmethod": "abstract"}
    return [known[name] for name in names if name in known]


# Write a method the way UML does. The object itself is left out.
def _method(node: ast.FunctionDef | ast.AsyncFunctionDef) -> Member:
    marks, given = _marks(node), copy.deepcopy(node.args)
    first = given.posonlyargs or given.args
    if first and "static" not in marks:
        first.pop(0)
        # A default belongs to a parameter, so there may not be more of them.
        given.defaults = given.defaults[-(len(given.posonlyargs) + len(given.args)) :] if given.posonlyargs or given.args else []
    for one in (*given.posonlyargs, *given.args, *given.kwonlyargs, given.vararg, given.kwarg):
        if one is not None:
            one.annotation = _type(one.annotation)
    result = _said(_type(node.returns))
    text = f"{_sign(node.name)} {node.name}({' '.join(ast.unparse(given).split())})" + (f": {result}" if result not in ("", "None") else "")
    return Member(node.name, text + "".join(f" «{mark}»" for mark in marks), node.lineno)


# List the attributes of a class with their types: first those in its body, then those that its methods set.
def _fields(node: ast.ClassDef) -> list[tuple[str, ast.expr | None, int]]:
    found: dict[str, tuple[ast.expr | None, int]] = {}

    # Take in an attribute. A type that is said later counts when there was none.
    def add(name: str, kind: ast.expr | None, line: int) -> None:
        if name.startswith("__") and name.endswith("__"):
            return
        known = found.get(name)
        found[name] = (kind, line) if known is None else (known[0] or kind, known[1])

    for one in _statements(node.body):
        if isinstance(one, ast.AnnAssign) and isinstance(one.target, ast.Name):
            add(one.target.id, _type(one.annotation), one.lineno)
        elif isinstance(one, ast.Assign):
            for target in one.targets:
                if isinstance(target, ast.Name):
                    add(target.id, _made(one.value), one.lineno)
    for method in _statements(node.body):
        if not isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)) or "static" in _marks(method) or "class" in _marks(method):
            continue
        given = [*method.args.posonlyargs, *method.args.args, *method.args.kwonlyargs]
        if not given:
            continue
        me, kinds = given[0].arg, {one.arg: _type(one.annotation) for one in given}
        for one in ast.walk(method):
            targets = one.targets if isinstance(one, ast.Assign) else [one.target] if isinstance(one, ast.AnnAssign) else []
            for target in targets:
                if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name) and target.value.id == me:
                    value = one.value
                    kind = _type(one.annotation) if isinstance(one, ast.AnnAssign) else kinds.get(value.id) if isinstance(value, ast.Name) else _made(value)
                    add(target.attr, kind, one.lineno)
    return [(name, *rest) for name, rest in found.items()]


# Say of which type a value is, when it is made by calling a class. Classes begin with a capital letter.
def _made(value: ast.expr | None) -> ast.expr | None:
    if isinstance(value, ast.Call):
        name = _dotted(value.func)
        if name is not None and name.rpartition(".")[2].lstrip("_")[:1].isupper():
            return value.func
    return None


# Say what sort of class it is.
def _about(node: ast.ClassDef, bases: list[str]) -> str:
    last = {name.rpartition(".")[2] for name in bases}
    marked = {(_dotted(one.func if isinstance(one, ast.Call) else one) or "").rpartition(".")[2] for one in node.decorator_list}
    if last & _ENUMS:
        return "enum"
    if "Protocol" in last:
        return "interface"
    if "dataclass" in marked or "NamedTuple" in last:
        return "dataclass"
    methods = [one for one in _statements(node.body) if isinstance(one, (ast.FunctionDef, ast.AsyncFunctionDef))]
    return "abstract" if last & _ABSTRACT or any("abstract" in _marks(one) for one in methods) else ""


# ---- all files ----


# Say whether a folder holds what others wrote, or what programs made.
def is_skipped(name: str) -> bool:
    return name.startswith(".") or name in SKIPPED or name.endswith(".egg-info")


# Tell one state of a file from another.
def _stamp(path: Path) -> Hashable:
    try:
        about = path.stat()
    except OSError:
        return None
    return about.st_ino, about.st_mtime_ns, about.st_size


class PythonClasses:
    # Knows the classes of all Python files in a folder and below. A file is read again only when it changed.
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self._name = self.folder.resolve().name
        # Which files cannot be read as Python right now. Their last classes stay.
        self.broken: set[str] = set()
        self.too_many = False
        self._files: dict[str, tuple[Hashable, _File]] = {}
        self._listed: list[str] = []
        self._ends: dict[str, list[tuple[str, ...]]] = {}
        # What was asked for, and the answers since the last change.
        self._answers: dict[str, list[ClassInfo]] = {}
        self._asked = False
        # What the last look saw that nobody has asked about yet, and whether the answers are old because of it.
        self._told: tuple | None = None
        # It counts up with every change that a look found, so that everybody can tell whether they know the newest.
        self.version = 0
        # The files that were compared with the disk since then. Between two looks nothing changes here.
        self._checked: set[str] = set()
        self._old = False

    # List all Python files, as paths seen from the folder.
    def _list(self) -> list[str]:
        found: list[str] = []
        self.too_many = False
        for folder, inside, names in os.walk(self.folder):
            inside[:] = sorted(name for name in inside if not is_skipped(name))
            for name in sorted(names):
                if name.endswith((".py", ".pyi")) and not name.startswith("."):
                    if len(found) == MOST_FILES:
                        self.too_many = True
                        return found
                    found.append(Path(os.path.relpath(os.path.join(folder, name), self.folder)).as_posix())
        return found

    # Say whether a file came, went or changed since the classes were asked for. The same news is told only once.
    def news(self) -> bool:
        if not self._asked:
            return False
        now = (self._list(), [_stamp(self.folder / name) for name in self._files])
        if now == (self._told or (self._listed, [stamp for stamp, _file in self._files.values()])):
            return False
        self._told, self._old = now, True
        self.version += 1
        return True

    # Read again what changed since the last look, and forget all answers when anything did.
    def _refresh(self) -> None:
        if self._asked and not self._old:
            return
        self._checked.clear()
        self._asked, self._old, self._told = True, False, None
        self._answers.clear()
        self._listed = self._list()
        self._files = {name: known for name, known in self._files.items() if name in self._listed}
        self.broken &= self._files.keys()
        # Modules are found by the last part of their names.
        ends = defaultdict(list)
        for name in self._listed:
            parts = tuple(name.rpartition(".")[0].split("/"))
            parts = parts[:-1] if parts[-1] == "__init__" and len(parts) > 1 else parts
            ends[parts[-1]].append((name, *parts))
        self._ends = dict(ends)

    # Read one file, or give what it said last while it is broken.
    def _file(self, name: str) -> _File:
        if name in self._checked:
            return self._files[name][1]
        self._checked.add(name)
        now, known = _stamp(self.folder / name), self._files.get(name)
        if known is not None and known[0] == now:
            return known[1]
        read = known[1] if known is not None else _File()
        self.broken.discard(name)
        try:
            if now is not None and now[2] <= MOST_BYTES:
                # Python itself knows best in which encoding a file is.
                read = _read((self.folder / name).read_bytes())
        except (OSError, SyntaxError, ValueError, RecursionError):
            self.broken.add(name)
        self._files[name] = (now, read)
        return read

    # List the classes of a file, or of a folder and below, in the order in which they are written.
    # The answer is that of the last look: ask "news" to look at the disk again.
    def of(self, source: str) -> list[ClassInfo]:
        self._refresh()
        source = os.path.normpath(source)
        if source not in self._answers:
            inside = [name for name in self._listed if source == "." or name == source or name.startswith(f"{source}/")]
            self._answers[source] = [self._info(name, called, node) for name in inside for called, node in self._file(name).classes.items()]
        return self._answers[source]

    # List all files that were found.
    def files(self) -> list[str]:
        self._refresh()
        return list(self._listed)

    # Say which class of the project a name means in a file, or in one of its classes. None means that it is none.
    def meaning(self, file: str, name: str, inside: str = "") -> str | None:
        self._refresh_once()
        return self._resolve(file, name, inside)

    # The same for classes and functions.
    def definition(self, file: str, name: str, inside: str = "") -> str | None:
        self._refresh_once()
        return self._resolve(file, name, inside, wide=True)

    # List the classes and functions of a file in their order.
    def names(self, file: str) -> list[str]:
        self._refresh()
        if file not in self._listed:
            return []
        known = self._file(file)
        return sorted([*known.classes, *known.functions], key=lambda name: known.functions[name] if name in known.functions else known.classes[name].lineno)

    # Find a module as another file sees it.
    def module(self, seen_from: str, up: int, name: str) -> str | None:
        return self._module(seen_from, up, name)

    # List what a file imports, as (steps up, module, name in it).
    def imports(self, file: str) -> list[tuple[int, str, str]]:
        return list(self._file(file).imports.values())

    # Get ready when nobody asked for anything yet.
    def _refresh_once(self) -> None:
        if not self._asked:
            self._refresh()

    # Describe one class.
    def _info(self, file: str, name: str, node: ast.ClassDef) -> ClassInfo:
        bases = [said for one in node.bases if (said := _dotted(one.value if isinstance(one, ast.Subscript) else one)) is not None]
        found = [(base, self._resolve(file, base, name)) for base in bases]
        fields, holds = _fields(node), {}
        for called, kind, _line in fields:
            for one in _names(kind):
                target = self._resolve(file, one, name)
                if target is not None:
                    holds[(called, target)] = None
        methods: dict[str, Member] = {}
        for one in _statements(node.body):
            if isinstance(one, (ast.FunctionDef, ast.AsyncFunctionDef)):
                # What sets a property has the same name and is no method of its own.
                methods.setdefault(one.name, _method(one))
        return ClassInfo(
            f"{file}:{name}", file, name, node.lineno, node.end_lineno or node.lineno, _about(node, bases),
            tuple(dict.fromkeys(target for _base, target in found if target is not None)),
            tuple(base for base, target in found if target is None),
            tuple(Member(called, f"{_sign(called)} {called}" + (f": {_said(kind)}" if kind is not None else ""), line) for called, kind, line in fields),
            tuple(methods.values()), tuple(holds),
        )  # fmt: skip

    # Find the file of a module, as seen from another file.
    def _module(self, seen_from: str, up: int, module: str) -> str | None:
        parts = tuple(module.split(".")) if module else ()
        if up:
            here = tuple(seen_from.split("/"))[:-up]
            if up > seen_from.count("/") + 1:
                return None
            stem = "/".join((*here, *parts))
            wanted = (f"{stem}.py", f"{stem}/__init__.py", f"{stem}.pyi") if parts else (f"{stem}/__init__.py" if stem else "__init__.py",)
            return next((name for name in wanted if name in self._listed), None)
        if not parts:
            return None
        fitting = [(name, whole) for name, *whole in self._ends.get(parts[-1], ()) if tuple(whole[-len(parts) :]) == parts]
        if not fitting and parts[0] == self._name:
            # The folder may be a package itself, and its files know it by its name.
            if len(parts) == 1:
                return "__init__.py" if "__init__.py" in self._listed else None
            stem = "/".join(parts[1:])
            return next((name for name in (f"{stem}.py", f"{stem}/__init__.py", f"{stem}.pyi") if name in self._listed), None)

        # A module begins where no package is around it. Of several the nearest one counts.
        def rank(one: tuple[str, list[str]]) -> tuple:
            name, whole = one
            outside = "/".join(whole[: -len(parts)])
            in_package = f"{outside}/__init__.py" in self._listed if outside else False
            return in_package, -len(os.path.commonprefix([name, seen_from])), len(name), name

        return min(fitting, key=rank)[0] if fitting else None

    # Find the class that a name means in a file, or in a class of it; "wide" finds functions too. None means that it is not in this project.
    def _resolve(self, file: str, name: str, inside: str = "", steps: int = MOST_STEPS, wide: bool = False) -> str | None:
        if steps == 0:
            return None
        known = self._file(file)
        # A name may be an inner class of what is around it.
        while inside:
            if f"{inside}.{name}" in known.classes:
                return f"{file}:{inside}.{name}"
            inside = inside.rpartition(".")[0]
        if name in known.classes or (wide and name in known.functions):
            return f"{file}:{name}"
        first, *rest = name.split(".")
        if first not in known.imports:
            for up, module in known.stars:
                there = self._module(file, up, module)
                found = self._resolve(there, name, steps=steps - 1, wide=wide) if there is not None and there != file else None
                if found is not None:
                    return found
            return None
        up, module, called = known.imports[first]
        if called:
            there = self._module(file, up, module)
            found = self._resolve(there, ".".join([called, *rest]), steps=steps - 1, wide=wide) if there is not None and there != file else None
            if found is not None:
                return found
            # What is imported may be a module itself.
            module, called = f"{module}.{called}" if module else called, ""
        # The longest part that is a module counts; behind it stands the class.
        for number in range(len(rest) - 1, -1, -1):
            there = self._module(file, up, ".".join([module, *rest[:number]]))
            if there is not None:
                return self._resolve(there, ".".join(rest[number:]), steps=steps - 1, wide=wide)
        return None
