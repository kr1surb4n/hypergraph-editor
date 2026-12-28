# Finds every place where a class or one of its members is meant in Python files, and prepares another name for it.

from __future__ import annotations

import ast
import io
import keyword
import re
import tokenize
import warnings
from collections.abc import Hashable, Iterable, Iterator
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

from hypergraph_library.model import NotPossible
from hypergraph_library.patches import Edit, Patch, edit_of
from hypergraph_library.pieces import NoPieces, Pieces, open_pieces
from hypergraph_library.python_classes import ClassInfo, PythonClasses, _dotted, _stamp
from hypergraph_library.shared_names import Use

_FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
_LOOPS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
# So many unsure places are listed; more would only hide the others.
MOST_UNSURE = 100


@dataclass(frozen=True)
class PythonName:
    # The name of a class, or of a member of a whole family of classes.
    words: str
    classes: tuple[str, ...]
    member: bool = False

    # Say it the way people know it.
    @property
    def shown(self) -> str:
        return self.words

    # The dialogs ask what kind of name it is.
    @property
    def kind(self) -> str:
        return "member" if self.member else "class"


@dataclass(eq=False)
class Scope:
    # A part of a file with names of its own: the file, a class or a function.
    node: ast.AST
    outer: Scope | None = None
    # What makes each name known here: "class", "import", "other" for a value, or "outside" when it is declared global.
    names: dict[str, str] = field(default_factory=dict)
    # What a value surely is: the type that is written beside it, or the call that makes it. Two answers are none.
    types: dict[str, ast.expr | None] = field(default_factory=dict)
    # The name of the class for a class of the project, with the outer ones in front.
    called: str = ""

    # Note that a name is made known here.
    def bind(self, name: str, how: str, kind: ast.expr | None = None) -> None:
        if name in self.names and self.names[name] != how and "import" in (how, self.names[name]):
            # "try: import x / except: x = None" still means the import.
            how = "import"
        self.names[name] = how
        if how == "other":
            known = self.types.get(name, kind)
            self.types[name] = kind if kind is not None and known is not None and ast.dump(known) == ast.dump(kind) else None

    # Find the scope in which a name is known when it is used here.
    def knows(self, name: str) -> Scope | None:
        here: Scope | None = self
        while here is not None:
            # The names of a class are not known in its methods.
            if name in here.names and (here is self or not isinstance(here.node, ast.ClassDef)):
                if here.names[name] != "outside":
                    return here
            here = here.outer
        return None


class PythonFile:
    # One file with exact places: the tree of Python, and which names are known where.
    def __init__(self, file: str, pieces: Pieces):
        self.file, self.pieces, self.text = file, pieces, pieces.text
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                self.tree = ast.parse(self.text)
            except (SyntaxError, ValueError, RecursionError) as error:
                raise NotPossible(f"“{Path(file).name}” cannot be read as Python right now") from error
        self._starts = [0, *(one.end() for one in re.finditer(r"\r\n|\r|\n", self.text))]
        # The scope of every node that opens one, and the scope in which every other node stands.
        self.scopes: dict[ast.AST, Scope] = {}
        self.nodes: list[tuple[ast.AST, Scope]] = []
        self._walk(self.tree, None)

    # Turn a line and a place in bytes, as Python counts, into a place in the text.
    def place(self, line: int, column: int) -> int:
        start = self._starts[line - 1]
        words = self.text[start : self._starts[line] if line < len(self._starts) else len(self.text)]
        return start + (column if words.isascii() else len(words.encode("utf-8")[:column].decode("utf-8", errors="ignore")))

    # Say where a node begins and ends.
    def span(self, node: ast.AST) -> tuple[int, int]:
        return self.place(node.lineno, node.col_offset), self.place(node.end_lineno, node.end_col_offset)

    # Find where a line begins, counted from 1, or the end of the text.
    def line_start(self, line: int) -> int:
        return self._starts[line - 1] if line <= len(self._starts) else len(self.text)

    # Give the words of a line without its end.
    def line_words(self, line: int) -> str:
        return self.text[self.line_start(line) : self.line_start(line + 1)].rstrip("\r\n")

    # Say on which line a place is, counted from 1.
    def line_of(self, place: int) -> int:
        from bisect import bisect_right

        return bisect_right(self._starts, place)

    # Find the name in the head of a class or function.
    def name_span(self, node: ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef) -> tuple[int, int]:
        start = self.place(node.lineno, node.col_offset)
        found = re.compile(r"(?:class|(?:async(?:\s|\\\r?\n)+)?def)(?:\s|\\\r?\n)+").match(self.text, start)
        start = found.end() if found else start
        return start, start + len(node.name)

    # Go through the tree once: note every node with its scope, and what is made known where.
    def _walk(self, node: ast.AST, scope: Scope | None) -> None:
        waiting: list[tuple[ast.AST, Scope | None]] = [(node, scope)]
        while waiting:
            node, scope = waiting.pop()
            if scope is not None:
                self.nodes.append((node, scope))
                self._bind(node, scope)
            children = list(ast.iter_child_nodes(node))
            if isinstance(node, (ast.Module, ast.ClassDef, *_FUNCTIONS, *_LOOPS)):
                inner = Scope(node, scope)
                if isinstance(node, ast.ClassDef) and (scope.called or isinstance(scope.node, ast.Module)):
                    inner.called = f"{scope.called}.{node.name}".lstrip(".")
                self.scopes[node] = inner
                # Decorators, defaults, bases and types stand outside of what they belong to.
                outside: list[ast.AST] = list(getattr(node, "decorator_list", []))
                if isinstance(node, ast.ClassDef):
                    outside += [*node.bases, *node.keywords]
                elif isinstance(node, _FUNCTIONS):
                    given = node.args
                    every = [*given.posonlyargs, *given.args, *given.kwonlyargs, *(one for one in (given.vararg, given.kwarg) if one)]
                    outside += [*given.defaults, *(one for one in given.kw_defaults if one), *(one.annotation for one in every if one.annotation), *([node.returns] if getattr(node, "returns", None) else [])]
                    for one in every:
                        inner.bind(one.arg, "other", one.annotation)
                    children = [child for child in children if child is not given]
                elif isinstance(node, _LOOPS):
                    outside.append(node.generators[0].iter)
                waiting += [(child, scope) for child in outside]
                waiting += [(child, inner) for child in children if not any(child is one for one in outside)]
                if isinstance(node, _LOOPS):
                    # The first source was put outside, so it may not be met again inside.
                    first = node.generators[0]
                    waiting = [one for one in waiting if one[0] is not first]
                    waiting += [(child, inner) for child in (first.target, *first.ifs)]
            else:
                waiting += [(child, scope) for child in children]

    # Note what one node makes known.
    def _bind(self, node: ast.AST, scope: Scope) -> None:
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            # A class inside of a function is no class of the project.
            of_project = isinstance(node, ast.ClassDef) and (scope.called or isinstance(scope.node, ast.Module))
            scope.bind(node.name, "class" if of_project else "other")
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for one in node.names:
                scope.bind(one.asname or one.name.partition(".")[0], "import")
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            for name in node.names:
                scope.names[name] = "outside"
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            scope.bind(node.target.id, "other", node.annotation)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            scope.bind(node.targets[0].id, "other", node.value if isinstance(node.value, ast.Call) else None)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            if scope.names.get(node.id) is None:
                # An assignment that says more is met before its name.
                scope.bind(node.id, "other")
            elif node.id in scope.types and not self._is_told(node, scope):
                scope.types[node.id] = None
        elif isinstance(node, ast.ExceptHandler) and node.name:
            scope.bind(node.name, "other", node.type)
        elif isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            scope.bind(node.name, "other")

    # Say whether a name is the target of an assignment that said its type already.
    def _is_told(self, node: ast.Name, scope: Scope) -> bool:
        return node in self._told

    # The targets of simple assignments.
    @cached_property
    def _told(self) -> set[ast.AST]:
        found = set()
        for one in ast.walk(self.tree):
            if isinstance(one, ast.AnnAssign):
                found.add(one.target)
            elif isinstance(one, ast.Assign) and len(one.targets) == 1:
                found.add(one.targets[0])
        return found

    # List comments and texts as (start, end, whether it is a comment).
    @cached_property
    def texts(self) -> list[tuple[int, int, bool]]:
        found, kinds = [], {tokenize.COMMENT: True, tokenize.STRING: False, getattr(tokenize, "FSTRING_MIDDLE", -1): False}
        starts = self._starts
        try:
            for token in tokenize.generate_tokens(io.StringIO(self.text, newline="").readline):
                if token.type in kinds and token.start[0] <= len(starts):
                    found.append((starts[token.start[0] - 1] + token.start[1], starts[min(token.end[0], len(starts)) - 1] + token.end[1], kinds[token.type]))
        except (tokenize.TokenError, SyntaxError):
            # What was read up to here still counts.
            pass
        return found


class PythonNames:
    # Follows the names of the classes in a folder.
    def __init__(self, classes: PythonClasses):
        self.classes = classes
        self.folder = classes.folder
        self._read: dict[str, tuple[Hashable, PythonFile]] = {}

    # Read a file with all its places, or take it as it was read before.
    def file(self, name: str) -> PythonFile:
        stamp, known = _stamp(self.folder / name), self._read.get(name)
        if known is None or known[0] != stamp or stamp is None:
            try:
                pieces = open_pieces(self.folder / name)
            except NoPieces as reason:
                raise NotPossible(str(reason)) from None
            # The same content needs no second reading, whatever its time says.
            same = known is not None and known[1].pieces.known == pieces.known
            self._read[name] = known = (stamp, known[1] if same else PythonFile(name, pieces))
        return known[1]

    # Describe a class, or say that it is gone.
    def info(self, id: str) -> ClassInfo:
        # Places in a file are only right when the file is still the same.
        self.classes.news()
        found = next((one for one in self.classes.of(id.rpartition(":")[0]) if one.id == id), None)
        if found is None:
            raise NotPossible(f"“{id.rpartition(':')[2]}” is not in the code any more")
        return found

    # Take the name of a class.
    def of_class(self, id: str) -> PythonName:
        return PythonName(self.info(id).name.rpartition(".")[2], (id,))

    # Take the name of a member, for all classes that share it because one extends the other.
    def of_member(self, id: str, member: str) -> PythonName:
        if member.startswith("__") and member.endswith("__"):
            raise NotPossible(f"“{member}” is a name that Python itself gives a meaning")
        return PythonName(member, tuple(self.family(id, member)), True)

    # List the classes for which a member is the same one, the given one first.
    def family(self, id: str, member: str) -> list[str]:
        every = {one.id: one for one in self.classes.of(".")}
        if id not in every:
            self.info(id)
        below: dict[str, list[str]] = {}
        for one in every.values():
            for base in one.extends:
                below.setdefault(base, []).append(one.id)
        # A name with two underscores is hidden from all other classes.
        if member.startswith("__"):
            return [id]
        has = {one.id for one in every.values() if any(part.name == member for part in (*one.fields, *one.methods))}
        found, waiting = dict.fromkeys([id]), [id]
        while waiting:
            one = waiting.pop()
            # Everything below has the member too; what is above counts when it has it, itself or from further above.
            near = [*below.get(one, ()), *(base for base in every[one].extends if base in every and self._above(base, every) & has)]
            for other in near:
                if other not in found:
                    found[other] = None
                    waiting.append(other)
        return list(found)

    # List a class and everything that it extends.
    def _above(self, id: str, every: dict[str, ClassInfo]) -> set[str]:
        found, waiting = set(), [id]
        while waiting:
            one = waiting.pop()
            if one not in found and one in every:
                found.add(one)
                waiting += every[one].extends
        return found

    # Find all places of a name: the sure ones of all files, and other places where it is only the same word.
    def find(self, name: PythonName) -> list[Use]:
        found: list[Use] = []
        self.classes.news()
        unsure = 0
        for file in self.classes.files():
            try:
                # Most files do not have the word at all, and need no closer look.
                if name.words.encode() not in (self.folder / file).read_bytes():
                    continue
                read = self.file(file)
            except (OSError, NotPossible):
                continue
            spots = _Finder(self, read, name).spots()
            for start in sorted(spots):
                sure = spots[start]
                unsure += not sure
                if sure or unsure <= MOST_UNSURE:
                    line = read.line_of(start)
                    found.append(Use(read.pieces.path, start, start + len(name.words), line, read.line_words(line).strip(), sure))
        return found

    # Say what speaks against a new name, or nothing.
    def about_new(self, name: PythonName, new: str) -> str:
        new = new.strip()
        if new == name.words:
            return "That is the old name"
        problem = name_problem(new)
        if problem:
            return problem
        every = {one.id: one for one in self.classes.of(".")}
        for id in name.classes:
            if not name.member:
                read = self.file(id.rpartition(":")[0])
                if new in read.scopes[read.tree].names:
                    return f"“{new}” is already used in “{read.file}”. Afterwards nobody could tell the two apart."
            elif id in every and any(one.name == new for one in (*every[id].fields, *every[id].methods)):
                return f"“{every[id].name}” has “{new}” already. Afterwards nobody could tell the two apart."
        outside = sorted({base for id in name.classes if id in every for base in every[id].outside if base != "object"}) if name.member else []
        return f"Something in {', '.join(outside)} may ask for the old name." if outside else ""

    # Prepare another name for some places. Nothing is written yet.
    def rename(self, name: PythonName, new: str, uses: Iterable[Use]) -> Edit:
        new = new.strip()
        problem = name_problem(new) or ("That is the old name" if new == name.words else "")
        if problem:
            raise NotPossible(problem)
        uses = list(uses)
        files = {one.path: self.file(one.path.relative_to(self.folder).as_posix()).pieces for one in uses}
        for one in uses:
            if files[one.path].text[one.start : one.end] != name.words:
                raise NotPossible(f"“{one.path.name}” was changed meanwhile. Try it again.")
        return edit_of(files.values(), [Patch(one.path, one.start, one.end, new) for one in uses])


# Say why a word cannot be a name in Python, or nothing.
def name_problem(word: str) -> str:
    if not word.isidentifier():
        return "A name has letters, digits and _, and does not begin with a digit"
    return f"“{word}” means something else in Python" if keyword.iskeyword(word) else ""


class _Finder:
    # Finds the places of one name in one file.
    def __init__(self, names: PythonNames, read: PythonFile, name: PythonName):
        self.names, self.classes, self.read, self.name = names, names.classes, read, name
        self.meant = set(name.classes)
        # Every place where the name begins, and whether it is sure.
        self.found: dict[int, bool] = {}

    # Find all places.
    def spots(self) -> dict[int, bool]:
        for node, scope in self.read.nodes:
            (self._member if self.name.member else self._class)(node, scope)
        if not self.name.member:
            self._words()
        return self.found

    # Note a place, when the word really stands there.
    def _note(self, start: int, sure: bool) -> None:
        if self.read.text.startswith(self.name.words, start):
            self.found[start] = sure or self.found.get(start, False)

    # Say which class of the project a name with points means here, or None.
    def _meaning(self, dotted: str, scope: Scope) -> str | None:
        first = dotted.partition(".")[0]
        knows = scope.knows(first)
        if knows is None or knows.names[first] not in ("class", "import"):
            # Names that come with a star are known to nobody here.
            return self.classes.meaning(self.read.file, dotted) if knows is None else None
        return self.classes.meaning(self.read.file, dotted, knows.called)

    # ---- classes ----

    # Look for the class in one node.
    def _class(self, node: ast.AST, scope: Scope) -> None:
        word, read = self.name.words, self.read
        if isinstance(node, ast.ClassDef) and node.name == word:
            if f"{read.file}:{read.scopes[node].called}" in self.meant:
                self._note(read.name_span(node)[0], True)
        elif isinstance(node, ast.Name) and node.id == word:
            if self._meaning(word, scope) in self.meant:
                self._note(read.span(node)[0], True)
        elif isinstance(node, ast.Attribute) and node.attr == word:
            dotted = _dotted(node)
            if dotted is not None and self._meaning(dotted, scope) in self.meant:
                self._note(read.span(node)[1] - len(word), True)
        elif isinstance(node, ast.ImportFrom):
            for one in node.names:
                if one.name == word and self.classes.meaning(read.file, one.asname or word) in self.meant:
                    start, end = read.span(one)
                    self._note(start, True)
                    if one.asname == word:
                        self._note(end - len(word), True)
        elif isinstance(node, ast.Assign) and any(isinstance(one, ast.Name) and one.id == "__all__" for one in node.targets):
            for one in ast.walk(node.value):
                if isinstance(one, ast.Constant) and one.value == word and self.classes.meaning(read.file, word) in self.meant:
                    self._in_text(one, True)
        for kind in _types_of(node):
            # A type that is written as a text means the same.
            for one in ast.walk(kind):
                if isinstance(one, ast.Constant) and isinstance(one.value, str) and self._said_type(one.value, scope):
                    self._in_text(one, True)

    # Say whether a type that is written as a text speaks of the class.
    def _said_type(self, words: str, scope: Scope) -> bool:
        try:
            tree = ast.parse(words.strip(), mode="eval")
        except (SyntaxError, ValueError):
            return False
        every = [_dotted(one) for one in ast.walk(tree) if isinstance(one, (ast.Name, ast.Attribute))]
        return any(one is not None and one.rpartition(".")[2] == self.name.words and self._meaning(one, scope) in self.meant for one in every)

    # Note the word everywhere in a text of the code.
    def _in_text(self, node: ast.Constant, sure: bool) -> None:
        start, end = self.read.span(node)
        for one in re.finditer(rf"\b{re.escape(self.name.words)}\b", self.read.text[start:end]):
            self._note(start + one.start(), sure)

    # Note the word in comments and texts; nobody can say there what is meant.
    def _words(self) -> None:
        pattern = re.compile(rf"\b{re.escape(self.name.words)}\b")
        for start, end, _comment in self.read.texts:
            for one in pattern.finditer(self.read.text, start, end):
                self.found.setdefault(one.start(), False)

    # ---- members ----

    # Look for the member in one node.
    def _member(self, node: ast.AST, scope: Scope) -> None:
        word, read = self.name.words, self.read
        if isinstance(node, ast.Attribute) and node.attr == word:
            kind = self._type_of(node.value, scope)
            if kind is None or kind & self.meant:
                self._note(read.span(node)[1] - len(word), kind is not None)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == word:
            if self._in_class(scope):
                self._note(read.name_span(node)[0], True)
        elif isinstance(node, ast.Name) and node.id == word:
            if self._in_class(scope) and word in scope.names:
                self._note(read.span(node)[0], True)
        elif isinstance(node, ast.Call):
            for one in node.keywords:
                if one.arg == word:
                    made = _dotted(node.func)
                    target = self._meaning(made, scope) if made is not None else None
                    if target in self.meant and self._takes_fields(target):
                        self._note(read.place(one.lineno, one.col_offset), True)
                    elif target in self.meant and self.names.info(target).outside:
                        # What it extends elsewhere may take fields by their names.
                        self._note(read.place(one.lineno, one.col_offset), False)
                    elif made is not None and made.rpartition(".")[2] == "replace":
                        self._note(read.place(one.lineno, one.col_offset), bool(node.args and (self._type_of(node.args[0], scope) or set()) & self.meant))
        elif isinstance(node, ast.MatchClass) and word in node.kwd_attrs:
            dotted = _dotted(node.cls)
            sure = dotted is not None and self._meaning(dotted, scope) in self.meant
            pattern = node.kwd_patterns[node.kwd_attrs.index(word)]
            # The name itself has no place in the tree, but it stands right before its pattern.
            before = read.text.rfind(word, read.span(node)[0], read.span(pattern)[0])
            if before >= 0 and (sure or dotted is None):
                self._note(before, sure)
        elif isinstance(node, ast.Constant) and node.value == word:
            # "getattr(x, 'name')" and tables of names may mean it.
            start, end = read.span(node)
            at = read.text.find(word, start, end)
            if at >= 0:
                self._note(at, self._in_class(scope) and "__slots__" in read.line_words(node.lineno))

    # Say whether something stands directly in the body of one of the classes.
    def _in_class(self, scope: Scope) -> bool:
        return bool(scope.called) and f"{self.read.file}:{scope.called}" in self.meant

    # Say whether fields are given by their names when an object is made.
    def _takes_fields(self, id: str) -> bool:
        try:
            info = self.names.info(id)
        except NotPossible:
            return False
        return info.about == "dataclass" and not any(one.name == "__init__" for one in info.methods)

    # Say of which classes a value can be. None means that nobody knows; an empty set, that it is surely none of the project.
    def _type_of(self, node: ast.expr, scope: Scope, steps: int = 6) -> set[str] | None:
        if steps == 0:
            return None
        if isinstance(node, ast.Call):
            made = _dotted(node.func)
            if made == "super":
                return self._own_class(scope)
            target = self._meaning(made, scope) if made is not None else None
            return {target} if target is not None else None
        if isinstance(node, ast.Name):
            knows = scope.knows(node.id)
            if knows is None:
                return None
            how = knows.names[node.id]
            if how in ("class", "import"):
                target = self._meaning(node.id, scope)
                # A module has no members of a class.
                return {target} if target is not None else set() if how == "import" else None
            if isinstance(knows.node, (ast.FunctionDef, ast.AsyncFunctionDef)) and knows.outer is not None and knows.outer.called:
                given = [*knows.node.args.posonlyargs, *knows.node.args.args]
                static = any((_dotted(one) or "") == "staticmethod" for one in knows.node.decorator_list)
                if given and given[0].arg == node.id and not static:
                    return {f"{self.read.file}:{knows.outer.called}"}
            kind = knows.types.get(node.id)
            if isinstance(kind, ast.Call):
                return self._type_of(kind, knows, steps - 1)
            return self._written(kind, knows)
        if isinstance(node, ast.Attribute):
            dotted = _dotted(node)
            target = self._meaning(dotted, scope) if dotted is not None else None
            if target is not None:
                return {target}
            owner = self._type_of(node.value, scope, steps - 1)
            return self._field_type(owner, node.attr) if owner else None
        if isinstance(node, (ast.Constant, ast.JoinedStr, ast.List, ast.Dict, ast.Set, ast.Tuple, *_LOOPS)):
            return set()
        return None

    # Say in which class of the project a function stands, for "super()".
    def _own_class(self, scope: Scope | None) -> set[str] | None:
        while scope is not None:
            if scope.called:
                return {f"{self.read.file}:{scope.called}"}
            scope = scope.outer
        return None

    # Read a written type: a class, or one of several with "|" or "Optional". A list of them is something else.
    def _written(self, kind: ast.expr | None, scope: Scope) -> set[str] | None:
        if isinstance(kind, ast.Constant) and isinstance(kind.value, str):
            try:
                kind = ast.parse(kind.value.strip(), mode="eval").body
            except (SyntaxError, ValueError):
                return None
        if kind is None:
            return None
        if isinstance(kind, ast.BinOp) and isinstance(kind.op, ast.BitOr):
            sides = [self._written(one, scope) for one in (kind.left, kind.right) if not (isinstance(one, ast.Constant) and one.value is None)]
            return None if any(one is None for one in sides) else set().union(*sides)
        if isinstance(kind, ast.Subscript):
            base = (_dotted(kind.value) or "").rpartition(".")[2]
            return self._written(kind.slice, scope) if base in ("Optional", "Final", "ClassVar", "Annotated") else set()
        dotted = _dotted(kind)
        if dotted is None:
            return None
        target = self._meaning(dotted, scope)
        # "Any" and what is not known can be everything; a plain type of Python cannot.
        return {target} if target is not None else set() if dotted in _PLAIN else None

    # Say of which class an attribute of a class is, when the code says exactly one type for it.
    def _field_type(self, owners: set[str], name: str) -> set[str] | None:
        every = {one.id: one for one in self.classes.of(".")}
        found: set[str] = set()
        for owner in owners:
            for id in self.names._above(owner, every):
                info = every[id]
                part = next((one for one in info.fields if one.name == name), None)
                if part is not None:
                    said = part.text.partition(": ")[2]
                    sides = [one.strip() for one in said.split("|") if one.strip() != "None"]
                    held = [target for called, target in info.holds if called == name]
                    # "list[Item]" holds an Item but is none.
                    if not sides or any("[" in one for one in sides) or len(held) != len(sides):
                        return set() if sides and all(one in _PLAIN or one.partition("[")[0] in _PLAIN for one in sides) else None
                    found |= set(held)
        return found or None


_PLAIN = {"int", "str", "float", "bool", "bytes", "list", "dict", "set", "tuple", "frozenset", "Path", "None"}


# List the types that are written at a node.
def _types_of(node: ast.AST) -> Iterator[ast.expr]:
    if isinstance(node, _FUNCTIONS) and not isinstance(node, ast.Lambda):
        given = node.args
        for one in (*given.posonlyargs, *given.args, *given.kwonlyargs, given.vararg, given.kwarg):
            if one is not None and one.annotation is not None:
                yield one.annotation
        if node.returns is not None:
            yield node.returns
    elif isinstance(node, ast.AnnAssign):
        yield node.annotation
