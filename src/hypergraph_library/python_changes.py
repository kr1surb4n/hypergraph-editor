# Changes classes in Python files the way UML says them: members, bases, new classes. As little text as possible changes.

from __future__ import annotations

import ast
import io
import re
import tokenize
from collections.abc import Iterable
from dataclasses import dataclass

from hypergraph_library.model import NotPossible
from hypergraph_library.patches import Edit, Patch, edit_of
from hypergraph_library.python_classes import PythonClasses, _marks, _said, _statements, _type
from hypergraph_library.python_names import PythonFile, PythonNames, name_problem
from hypergraph_library.shared_names import Use

_METHODS = (ast.FunctionDef, ast.AsyncFunctionDef)


@dataclass(frozen=True)
class Said:
    # What a line in UML says: a name, and a type with a value, or parameters with a result.
    name: str
    kind: str = ""
    value: str = ""
    method: bool = False
    given: ast.arguments | None = None
    # The parameters as they were typed.
    parts: tuple[str, ...] = ()


# Read an expression that somebody typed.
def _expression(words: str, what: str) -> ast.expr:
    try:
        # Brackets around it keep a text with two lines from being two statements.
        tree = ast.parse(f"({words}\n)", mode="eval").body
    except (SyntaxError, ValueError):
        raise NotPossible(f"This {what} cannot be read: {words}") from None
    return tree


# Split words at commas that stand outside of brackets and texts.
def _split(words: str) -> list[str]:
    parts, depth, start = [], 0, 0
    lines = words.split("\n")
    starts = [0]
    for line in lines:
        starts.append(starts[-1] + len(line) + 1)
    try:
        for token in tokenize.generate_tokens(io.StringIO(f"{words}\n").readline):
            if token.type == tokenize.OP:
                depth += (token.string in "([{") - (token.string in ")]}")
                if token.string == "," and depth == 0:
                    at = starts[token.start[0] - 1] + token.start[1]
                    parts.append(words[start:at])
                    start = at + 1
    except (tokenize.TokenError, SyntaxError):
        raise NotPossible(f"These parameters cannot be read: {words}") from None
    return [one.strip() for one in (*parts, words[start:]) if one.strip()]


# Read a line that is written as in UML: "name: type = value" or "name(parameters): result". Signs in front may be left out.
def read_line(words: str) -> Said:
    words = " ".join(re.sub(r"«[^»]*»", "", words).split())
    sign = words[:1] if words[:1] in "+-#" else ""
    words = words[len(sign) :].strip()
    found = re.match(r"\w+", words)
    if not found:
        raise NotPossible("Write it like “name: type” or “name(parameter: type): result”")
    name, rest = found.group(), words[found.end() :].strip()
    problem = name_problem(name)
    if problem:
        raise NotPossible(problem)
    # The sign says who may use it, and Python says that with lines in front of the name.
    name = {"#": "_", "-": "__"}.get(sign, "") + name if not name.startswith("_") else name
    if not rest.startswith("("):
        if rest and rest[0] not in ":=":
            raise NotPossible("Behind the name of an attribute comes “: type” or “= value”")
        kind, value = _kind_and_value(rest)
        return Said(name, kind, value)
    # The parameters end at the bracket that closes them.
    depth, end = 0, None
    try:
        for token in tokenize.generate_tokens(io.StringIO(rest + "\n").readline):
            if token.type == tokenize.OP:
                depth += (token.string in "([{") - (token.string in ")]}")
                if depth == 0:
                    end = token.end[1]
                    break
    except (tokenize.TokenError, SyntaxError):
        pass
    if end is None:
        raise NotPossible("A bracket is missing")
    inside, result = rest[1 : end - 1].strip(), rest[end:].strip()
    if result.startswith("->"):
        result = f":{result[2:]}"
    if result and not result.startswith(":"):
        raise NotPossible("Behind the brackets of a method comes “: result”")
    result = result[1:].strip()
    if result:
        _expression(result, "result")
    try:
        # A comma, a star or a line between parameters means the same as in Python.
        given = ast.parse(f"def _({inside}): pass").body[0].args
    except (SyntaxError, ValueError):
        raise NotPossible(f"These parameters cannot be read: {inside}") from None
    return Said(name, result, method=True, given=given, parts=tuple(_split(inside)))


# Split ": type = value" into its two parts and check both.
def _kind_and_value(rest: str) -> tuple[str, str]:
    kind, value = (rest[1:], "") if rest.startswith(":") else ("", rest)
    if rest.startswith(":"):
        try:
            tree = ast.parse(f"_: {kind.strip()}").body
            if len(tree) != 1 or not isinstance(tree[0], ast.AnnAssign):
                raise ValueError
            whole = f"_: {kind.strip()}"
            said = ast.get_source_segment(whole, tree[0].annotation)
            # Brackets around a whole type belong to it.
            value = ast.get_source_segment(whole, tree[0].value) if tree[0].value is not None else ""
            return (said if value else kind.strip()), value
        except (SyntaxError, ValueError):
            raise NotPossible(f"This type cannot be read:{kind}") from None
    if value:
        value = value[1:].strip()
        _expression(value, "value")
    return kind, value


class PythonChanges:
    # Prepares changes of the classes in a folder. Nothing is written before somebody does an edit.
    def __init__(self, classes: PythonClasses, names: PythonNames | None = None):
        self.classes = classes
        self.folder = classes.folder
        self.names = names or PythonNames(classes)

    # Find a class in its file.
    def _class(self, id: str) -> tuple[PythonFile, ast.ClassDef]:
        info = self.names.info(id)
        read = self.names.file(info.file)
        node = next((one for one, scope in read.scopes.items() if scope.called == info.name), None)
        if node is None:
            raise NotPossible(f"“{info.name}” is not in the code any more")
        return read, node

    # Find all statements that define a member. For an attribute these are assignments, for a method its definitions.
    def _definitions(self, node: ast.ClassDef, member: str) -> tuple[list[ast.stmt], bool]:
        body = list(_statements(node.body))
        methods = [one for one in body if isinstance(one, _METHODS) and one.name == member]
        if methods:
            return methods, True
        found = [one for one in body if any(isinstance(target, ast.Name) and target.id == member for target in _targets(one))]
        for method in body:
            if isinstance(method, _METHODS) and not {"static", "class"} & set(_marks(method)):
                given = [*method.args.posonlyargs, *method.args.args]
                me = given[0].arg if given else None
                found += [one for one in ast.walk(method) for target in _targets(one) if isinstance(target, ast.Attribute) and target.attr == member and isinstance(target.value, ast.Name) and target.value.id == me]
        return sorted(found, key=lambda one: (one.lineno, one.col_offset)), False

    # Finish patches of one file, and refuse what would not be Python any more.
    def _edit(self, *patches: tuple[PythonFile, int, int, str]) -> Edit:
        files = {read.file: read.pieces for read, *_rest in patches}
        for name, pieces in files.items():
            text, end = "", 0
            for read, start, stop, new in sorted((one for one in patches if one[0].file == name), key=lambda one: one[1:3]):
                text, end = text + pieces.text[end:start] + new, stop
            try:
                compile(text + pieces.text[end:], name, "exec", flags=ast.PyCF_ONLY_AST, dont_inherit=True)
            except (SyntaxError, ValueError) as error:
                raise NotPossible(f"“{name}” would not be Python any more: {getattr(error, 'msg', error)}") from None
        return edit_of(files.values(), [Patch(read.pieces.path, start, end, new) for read, start, end, new in patches])

    # ---- one member ----

    # Say a member the way UML writes it, without signs, ready to be changed.
    def shown(self, id: str, member: str) -> str:
        info = self.names.info(id)
        found = next((one for one in (*info.fields, *info.methods) if one.name == member), None)
        if found is None:
            raise NotPossible(f"“{info.name}” has no “{member}” any more")
        return re.sub(r"\s*«[^»]*»", "", found.text)[2:]

    # Give a member what a typed line says. Its name must stay; another name is a matter of all files.
    def change(self, id: str, member: str, words: str) -> Edit:
        said, before = read_line(words), read_line(self.shown(id, member))
        read, node = self._class(id)
        if said.name != member:
            raise NotPossible("Another name has to change everywhere; that is “Rename”")
        if said.method != before.method:
            raise NotPossible(f"“{member}” is {'a method, so it needs brackets' if before.method else 'an attribute, so it has no brackets'}")
        definitions, method = self._definitions(node, member)
        if not definitions:
            raise NotPossible(f"“{member}” is not in the code any more")
        if method != said.method:
            raise NotPossible(f"“{member}” is an attribute and a method at once. Double-click the name of the class to edit the code.")
        if method:
            if len(definitions) > 1:
                raise NotPossible(f"“{member}” is defined {len(definitions)} times. Double-click the name of the class to edit the code.")
            return self._change_method(read, definitions[0], said, before)
        return self._change_attribute(read, node, member, definitions, said, before)

    # Change parameters and result in the head of a method, each only when it is different.
    def _change_method(self, read: PythonFile, node: ast.FunctionDef | ast.AsyncFunctionDef, said: Said, before: Said) -> Edit:
        opening, closing, colon = self._head(read, node)
        patches = []
        if ast.dump(said.given) != ast.dump(before.given):
            if any(opening < start < closing for start, _end, comment in read.texts if comment):
                raise NotPossible("There are comments between the parameters. Double-click the name of the class to edit the code.")
            # What stays the same keeps the words it had, with their quotes and spaces.
            old = _split(read.text[opening + 1 : closing])
            first = [] if "static" in _marks(node) or not (node.args.posonlyargs or node.args.args) else [old.pop(0)]
            kept = dict(zip(before.parts, old)) if len(before.parts) == len(old) else {}
            fresh = [kept.get(one, one) for one in said.parts]
            # A line that ended the positional ones right behind "self" has nothing in front of it to end.
            patches.append((read, opening + 1, closing, ", ".join([*first, *fresh])))
        if _same(said.kind, before.kind) is False:
            start = read.span(node.returns)[1] if node.returns is not None else closing + 1
            patches.append((read, closing + 1, max(start, self._behind(read, start, colon)), f" -> {said.kind}" if said.kind else ""))
        return self._edit(*patches) if patches else Edit(())

    # Find where a result ends that may stand in brackets: right before the colon, without spaces.
    def _behind(self, read: PythonFile, start: int, colon: int) -> int:
        return start + len(read.text[start:colon].rstrip())

    # Find the brackets and the colon in the head of a method.
    def _head(self, read: PythonFile, node: ast.stmt) -> tuple[int, int, int]:
        start = read.name_span(node)[1]
        text = read.text[start:]
        offset = [start, *(start + one.end() for one in re.finditer(r"\n", text))]
        depth, opening, closing = 0, None, None
        try:
            for token in tokenize.generate_tokens(io.StringIO(text, newline="").readline):
                if token.type != tokenize.OP:
                    continue
                at = offset[token.start[0] - 1] + token.start[1]
                if token.string in "([{":
                    # What a method is general over stands in front, in square brackets.
                    if depth == 0 and opening is None and token.string == "(":
                        opening = at
                    depth += 1
                elif token.string in ")]}":
                    depth -= 1
                    if depth == 0 and closing is None and opening is not None:
                        closing = at
                elif token.string == ":" and depth == 0:
                    return (opening if opening is not None else at), (closing if closing is not None else at), at
        except (tokenize.TokenError, SyntaxError, IndentationError):
            pass
        raise NotPossible("The head of this definition cannot be read")

    # Change type and value of an attribute.
    def _change_attribute(self, read: PythonFile, owner: ast.ClassDef, member: str, definitions: list[ast.stmt], said: Said, before: Said) -> Edit:
        # The type stands where it is written already, or else at the first place.
        node = next((one for one in definitions if isinstance(one, ast.AnnAssign)), definitions[0])
        patches = []
        if isinstance(node, ast.AugAssign) or (isinstance(node, ast.Assign) and (len(node.targets) > 1 or not isinstance(node.targets[0], (ast.Name, ast.Attribute)))):
            raise NotPossible(f"“{member}” gets its value together with others. Double-click the name of the class to edit the code.")
        target = node.target if isinstance(node, ast.AnnAssign) else node.targets[0]
        if _same(said.kind, before.kind) is False:
            end = read.span(target)[1]
            if isinstance(node, ast.AnnAssign):
                if not said.kind and node.value is None and not said.value:
                    raise NotPossible(f"“{member}” is only known by its type, so it needs one")
                patches.append((read, end, read.span(node.annotation)[1], f": {said.kind}" if said.kind else ""))
            elif said.kind:
                patches.append((read, end, end, f": {said.kind}"))
        if said.value:
            if node.value is not None:
                patches.append((read, *read.span(node.value), said.value))
            else:
                end = read.span(node)[1]
                patches.append((read, end, end, f" = {said.value}"))
        return self._edit(*patches) if patches else Edit(())

    # ---- new and gone ----

    # Say how a file indents one step more.
    def _step(self, read: PythonFile) -> str:
        found = re.search(r"^([ \t]+)\S", read.text, re.M)
        return "\t" if found and found.group(1).startswith("\t") else (found.group(1) if found and len(found.group(1)) in (2, 3, 4, 8) else "    ")

    # Say how far a line is indented.
    def _indent(self, read: PythonFile, node: ast.stmt) -> str:
        return re.match(r"[ \t]*", read.line_words(node.lineno)).group()

    # Add a member that is written as in UML.
    def add(self, id: str, words: str) -> Edit:
        said = read_line(words)
        read, node = self._class(id)
        info = self.names.info(id)
        if any(one.name == said.name for one in (*info.fields, *info.methods)):
            raise NotPossible(f"“{info.name}” has “{said.name}” already")
        if not said.method and not said.kind and not said.value:
            raise NotPossible(f"An attribute needs a type or a value: “{said.name}: int” or “{said.name} = 0”")
        own, step = self._indent(read, node), self._step(read)
        inline = node.body[0].lineno == self._colon_line(read, node)
        inner = own + step if inline else self._indent(read, node.body[0])
        if said.method:
            given = ", ".join(["self", *said.parts])
            lines = [f"{inner}def {said.name}({given}){f' -> {said.kind}' if said.kind else ''}:", f"{inner}{step}pass"]
        else:
            lines = [f"{inner}{said.name}" + (f": {said.kind}" if said.kind else "") + (f" = {said.value}" if said.value else "")]
        new = "\n".join(lines) + "\n"
        only = len(node.body) == 1 and _is_nothing(node.body[0])
        if inline:
            # The body goes to lines of its own, or away when it says nothing.
            start, end = read.span(node.body[0])[0], read.line_start(node.end_lineno + 1)
            before = len(read.text[:start].rstrip(" \t"))
            body = "" if only else f"{inner}{read.text[start:end].strip()}\n" + ("\n" if said.method else "")
            return self._edit((read, before, end, f"\n{body}{new}"))
        if only:
            return self._edit((read, read.line_start(node.body[0].lineno), read.line_start(node.body[0].end_lineno + 1), self._ended(read, node, new)))
        if said.method:
            return self._edit(self._at_line(read, node.end_lineno + 1, f"\n{new}"))
        # A new attribute follows the last one, or the words that explain the class, or it comes first.
        fields = [one for one in node.body if isinstance(one, (ast.Assign, ast.AnnAssign))]
        words_first = [one for one in node.body[:1] if isinstance(one, ast.Expr) and isinstance(one.value, ast.Constant) and isinstance(one.value.value, str)]
        after = (fields or words_first)[-1:]
        if after:
            return self._edit(self._at_line(read, after[0].end_lineno + 1, new))
        first = node.body[0]
        top = min([first.lineno, *(one.lineno for one in getattr(first, "decorator_list", []))])
        gap = "\n" if isinstance(first, (*_METHODS, ast.ClassDef)) else ""
        return self._edit((read, read.line_start(self._with_comments(read, top)), read.line_start(self._with_comments(read, top)), new + gap))

    # Leave out the last line break when the file did not end with one either.
    def _ended(self, read: PythonFile, node: ast.stmt, new: str) -> str:
        return new if read.text[: read.line_start(node.end_lineno + 1)].endswith(("\n", "\r")) else new[:-1]

    # Say what to put in at the beginning of a line. At the end of a file the line before may not be ended.
    def _at_line(self, read: PythonFile, line: int, new: str) -> tuple[PythonFile, int, int, str]:
        at = read.line_start(line)
        ended = not at or read.text[at - 1] in "\r\n"
        return read, at, at, new if ended else f"\n{new[:-1]}"

    # Find the line on which the head of a class ends.
    def _colon_line(self, read: PythonFile, node: ast.ClassDef) -> int:
        return read.line_of(self._head(read, node)[2])

    # Find the first line of the comments that stand right above a line.
    def _with_comments(self, read: PythonFile, line: int) -> int:
        while line > 1 and read.line_words(line - 1).strip().startswith("#") and re.match(r"[ \t]*", read.line_words(line - 1)).group() == re.match(r"[ \t]*", read.line_words(line)).group():
            line -= 1
        return line

    # Say which lines a statement fills, with its decorators, its comments and the empty lines that divide it from the next.
    def _lines(self, read: PythonFile, node: ast.stmt) -> tuple[int, int]:
        top = min([node.lineno, *(one.lineno for one in getattr(node, "decorator_list", []))])
        first, last = self._with_comments(read, top), node.end_lineno
        # A comment that opens the file speaks of the file.
        if first == 1 and top != 1:
            first = top
        count = len(read._starts) - (read.text.endswith(("\n", "\r")) or not read.text)
        above = first == 1 or not read.line_words(first - 1).strip() or read.line_words(first - 1).rstrip().endswith(":")
        if above:
            while last < count and not read.line_words(last + 1).strip():
                last += 1
            if last >= count:
                # At the end of the file the empty lines above go instead.
                last = count
                while first > 1 and not read.line_words(first - 1).strip():
                    first -= 1
        return first, last

    # Take statements out. A body that would be empty says "pass" instead.
    def _without(self, read: PythonFile, gone: list[ast.stmt]) -> list[tuple[PythonFile, int, int, str]]:
        patches = []
        chosen = {id(one) for one in gone}
        for holder in ast.walk(read.tree):
            for part in ("body", "orelse", "finalbody"):
                body = getattr(holder, part, None)
                mine = [one for one in body if id(one) in chosen] if isinstance(body, list) else []
                if not mine:
                    continue
                empty = len(mine) == len(body) and not isinstance(holder, ast.Module)
                for number, one in enumerate(mine):
                    shared = any(other is not one and (other.lineno <= one.end_lineno and other.end_lineno >= one.lineno) for other in body) or not read.text[read.line_start(one.lineno) : read.span(one)[0]].strip() == ""
                    if empty and number == 0 or shared:
                        # Something else is on this line, or something has to stand here.
                        top = min([read.span(one)[0], *(read.text.rfind("@", 0, read.span(mark)[0]) for mark in getattr(one, "decorator_list", []))])
                        patches.append((read, top, read.span(one)[1], "pass"))
                    else:
                        first, last = self._lines(read, one)
                        patches.append((read, read.line_start(first), read.line_start(last + 1), ""))
        return patches

    # Take a member out of its class. Give also the places that still use it.
    def delete_member(self, id: str, member: str) -> tuple[Edit, list[Use]]:
        read, node = self._class(id)
        definitions, _method = self._definitions(node, member)
        if not definitions:
            raise NotPossible(f"“{member}” is not in the code any more")
        for one in definitions:
            if len(_targets(one)) > 1 or (isinstance(one, ast.Assign) and not isinstance(one.targets[0], (ast.Name, ast.Attribute))):
                raise NotPossible(f"“{member}” gets its value together with others. Double-click the name of the class to edit the code.")
        patches = self._without(read, definitions)
        # Methods of Python itself are used by Python, and nobody writes their names.
        uses = [] if member.startswith("__") and member.endswith("__") else self.names.find(self.names.of_member(id, member))
        others = {f"{one}" for one in self.names.family(id, member) if one != id and self._defines(one, member)} if uses else set()
        return self._edit(*patches), self._left(uses, patches, others)

    # Say whether a class defines a member itself.
    def _defines(self, id: str, member: str) -> bool:
        info = self.names.info(id)
        return any(one.name == member for one in (*info.fields, *info.methods))

    # List the sure places that do not go with the patches.
    def _left(self, uses: Iterable[Use], patches: list[tuple[PythonFile, int, int, str]], others: set[str] = frozenset()) -> list[Use]:
        left = [one for one in uses if one.sure and not any(one.path == read.pieces.path and start <= one.start < end for read, start, end, _new in patches)]
        # Other classes of the family that define it themselves go on having it.
        own = {(self.folder / id.rpartition(":")[0], start) for id in others for start in self._heads(id, left)}
        return [one for one in left if (one.path, one.start) not in own]

    # Find the places among uses where a class itself defines something.
    def _heads(self, id: str, uses: list[Use]) -> list[int]:
        read, node = self._class(id)
        names = []
        for one in _statements(node.body):
            names += [read.name_span(one)[0]] if isinstance(one, _METHODS) else [read.span(target)[0] for target in _targets(one)]
        return [use.start for use in uses if use.path == read.pieces.path and use.start in names]

    # Take a class out of its file, and out of the imports of other files. Give also the places that still use it.
    def delete_class(self, id: str) -> tuple[Edit, list[Use]]:
        read, node = self._class(id)
        uses = self.names.find(self.names.of_class(id))
        patches = self._without(read, [node])
        word = node.name
        for path in dict.fromkeys(one.path for one in uses if one.sure):
            other = self.names.file(path.relative_to(self.folder).as_posix())
            places = {one.start for one in uses if one.path == path and one.sure}
            for one in ast.walk(other.tree):
                if isinstance(one, ast.ImportFrom) and any(alias.name == word and other.span(alias)[0] in places for alias in one.names):
                    patches += self._import_without(other, one, word)
        return self._edit(*patches), self._left(uses, patches)

    # Take one name out of an import. When it was the only one, the whole import goes.
    def _import_without(self, read: PythonFile, node: ast.ImportFrom, word: str) -> list[tuple[PythonFile, int, int, str]]:
        if len(node.names) == 1:
            start, end = read.span(node)
            whole = read.text[read.line_start(node.lineno) : start].strip() == "" and not read.text[end : read.line_start(node.end_lineno + 1)].strip()
            inside = next(holder for holder in ast.walk(read.tree) if any(node in getattr(holder, part, ()) for part in ("body", "orelse", "finalbody") if isinstance(getattr(holder, part, None), list)))
            alone = not isinstance(inside, ast.Module)
            return [(read, read.line_start(node.lineno), read.line_start(node.end_lineno + 1), "")] if whole and not alone else [(read, start, end, "pass")]
        number = next(at for at, one in enumerate(node.names) if one.name == word)
        start, end = read.span(node.names[number])
        if number + 1 < len(node.names):
            return [(read, start, read.span(node.names[number + 1])[0], "")]
        return [(read, read.span(node.names[number - 1])[1], end, "")]

    # ---- bases and new classes ----

    # Let a class extend another one. What has to be imported for it is imported.
    def extend(self, id: str, base: str) -> Edit:
        info, other = self.names.info(id), self.names.info(base)
        if id == base:
            raise NotPossible("A class cannot extend itself")
        if base in info.extends:
            raise NotPossible(f"“{info.name}” extends “{other.name}” already")
        every = {one.id: one for one in self.classes.of(".")}
        if id in self.names._above(base, every):
            raise NotPossible(f"That would be a circle: “{other.name}” extends “{info.name}”")
        read, node = self._class(id)
        patches, word = [], other.name
        if other.file == info.file:
            if other.line > info.line:
                raise NotPossible(f"“{other.name}” stands below “{info.name}” in “{info.file}”, and Python reads from the top. Move it up first.")
        else:
            word, new = self._import(read, info.file, other)
            patches += new
        if node.bases:
            end = read.span(node.bases[-1])[1]
            patches.append((read, end, end, f", {word}"))
        elif node.keywords:
            start = read.place(node.keywords[0].lineno, node.keywords[0].col_offset)
            patches.append((read, start, start, f"{word}, "))
        else:
            start = self._bracket_end(read, node)
            patches.append((read, *start, f"({word})"))
        return self._edit(*patches)

    # Find what stands between the name (with what it is general over) and the colon of a class without bases.
    def _bracket_end(self, read: PythonFile, node: ast.ClassDef) -> tuple[int, int]:
        opening, _closing, colon = self._head(read, node)
        words = read.text[:colon].rstrip()
        start = opening if read.text[opening] == "(" else len(words)
        return start, colon

    # Say by which name a class of another file is known in a file, and what has to be written for it.
    def _import(self, read: PythonFile, file: str, other) -> tuple[str, list[tuple[PythonFile, int, int, str]]]:
        top, first, *rest = read.scopes[read.tree], *other.name.split(".")
        behind = "".join(f".{one}" for one in rest)
        for known in top.names:
            # It may be known already, also under another name.
            if top.names[known] == "import" and self.classes.meaning(file, known + behind) == other.id:
                return known + behind, []
        if first in top.names:
            raise NotPossible(f"“{first}” means something else in “{file}” already")
        if file in self._reaches(other.file):
            raise NotPossible(f"“{other.file}” imports “{file}”, so “{file}” cannot import it too")
        module = self._module_name(file, other.file)
        if module is None:
            raise NotPossible(f"I do not know by which name “{file}” could import “{other.file}”")
        line = f"from {module} import {first}\n"
        # It follows the last import at the top; without any it follows the words that open the file.
        imports = [one for one in read.tree.body if isinstance(one, (ast.Import, ast.ImportFrom))]
        node_at = self._first_use(read)
        imports = [one for one in imports if one.lineno < node_at]
        if imports:
            return first + behind, [self._at_line(read, imports[-1].end_lineno + 1, line)]
        body = read.tree.body
        if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
            return first + behind, [self._at_line(read, body[0].end_lineno + 1, f"\n{line}")]
        at = 1
        # The first lines may say how to run the file and in which encoding it is.
        while read.line_words(at).startswith("#") and at < len(read._starts) and (at == 1 and read.line_words(at).startswith("#!") or "coding" in read.line_words(at)):
            at += 1
        gap = "\n" if not read.line_words(at).strip() else "\n\n"
        return first + behind, [(read, read.line_start(at), read.line_start(at), line + gap)]

    # Say on which line the first class of a file stands, because an import below it would come too late.
    def _first_use(self, read: PythonFile) -> int:
        return min((one.lineno for one in read.tree.body if isinstance(one, ast.ClassDef)), default=len(read._starts) + 1)

    # List all files that a file needs when it is loaded, directly or through others.
    def _reaches(self, file: str) -> set[str]:
        found, waiting = set(), [file]
        while waiting:
            one = waiting.pop()
            try:
                tree = self.names.file(one).tree
            except NotPossible:
                continue
            for node in _statements(tree.body):
                there = []
                if isinstance(node, ast.Import):
                    there = [self.classes.module(one, 0, name.name) for name in node.names]
                elif isinstance(node, ast.ImportFrom):
                    there = [self.classes.module(one, node.level, node.module or "")]
                    there += [self.classes.module(one, node.level, f"{node.module}.{name.name}" if node.module else name.name) for name in node.names]
                for name in there:
                    if name is not None and name not in found:
                        found.add(name)
                        waiting.append(name)
        return found

    # Say how a file imports another one: as others do it already, or as the packages around them say.
    def _module_name(self, file: str, other: str) -> str | None:
        there = other.rpartition(".")[0].split("/")
        there = there[:-1] if there[-1] == "__init__" else there
        files = set(self.classes.files())
        # Everything from the outermost folder that is a package belongs to the name.
        start = len(there) - 1
        while start > 0 and "/".join([*there[:start], "__init__.py"]) in files:
            start -= 1
        whole = ".".join(there[start:])
        ways = [whole] if start or len(there) == 1 or "/".join([*there[:1], "__init__.py"]) in files else []
        ways += [".".join(there[at:]) for at in range(len(there)) if ".".join(there[at:]) not in ways]
        used = self._used_modules(files)
        beside = file.rpartition("/")[0] == other.rpartition("/")[0]
        for way in ways:
            if way and self.classes.module(file, 0, way) == other and (way in used or beside or (way == whole and "." in way)):
                return way if all(part.isidentifier() for part in way.split(".")) else None
        return None

    # List the names under which modules are imported anywhere.
    def _used_modules(self, files: Iterable[str]) -> set[str]:
        found = set()
        for file in files:
            known = self.classes.imports(file)
            found |= {module for up, module, _name in known if not up}
        return found

    # Let a class not extend another one any more. The import stays, because others may need it.
    def leave(self, id: str, base: str) -> Edit:
        read, node = self._class(id)
        names = self.names.info(id)
        found = None
        for number, one in enumerate(node.bases):
            dotted = ast.unparse(one.value if isinstance(one, ast.Subscript) else one)
            if self.classes.meaning(names.file, dotted, names.name.rpartition(".")[0]) == base:
                found = number
        if found is None:
            raise NotPossible(f"“{names.name}” does not extend it any more")
        parts = [read.span(one) for one in node.bases] + [(read.place(one.lineno, one.col_offset), read.span(one.value)[1]) for one in node.keywords]
        if len(parts) == 1:
            opening, closing, _colon = self._head(read, node)
            return self._edit((read, opening, closing + 1, ""))
        if found + 1 < len(parts):
            return self._edit((read, parts[found][0], parts[found + 1][0], ""))
        return self._edit((read, parts[found - 1][1], parts[found][1], ""))

    # Write a new class at the end of a file. It may extend another one.
    def new_class(self, file: str, name: str, base: str | None = None) -> Edit:
        name = name.strip()
        problem = name_problem(name)
        if problem:
            raise NotPossible(problem)
        read = self.names.file(file)
        if name in read.scopes[read.tree].names:
            raise NotPossible(f"“{name}” is already used in “{file}”")
        patches, word = [], ""
        if base is not None:
            other = self.names.info(base)
            word = other.name
            if other.file != file:
                word, patches = self._import(read, file, other)
        end = len(read.text)
        kept = len(read.text.rstrip())
        gap = "\n\n\n" if kept else ""
        patches.append((read, kept, end, f"{gap}class {name}{f'({word})' if word else ''}:\n{self._step(read)}pass\n"))
        return self._edit(*patches)


# List what a statement gives a value to.
def _targets(node: ast.AST) -> list[ast.expr]:
    if isinstance(node, (ast.AnnAssign, ast.AugAssign)):
        return [node.target]
    if not isinstance(node, ast.Assign):
        return []
    return [one for target in node.targets for one in (target.elts if isinstance(target, (ast.Tuple, ast.List)) else [target])]


# Say whether a statement is only there because something has to be.
def _is_nothing(node: ast.stmt) -> bool:
    return isinstance(node, ast.Pass) or (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and node.value.value is ...)


# Say whether two types mean the same, whatever spaces and quotes they have.
def _same(one: str, other: str) -> bool:
    return (_said(_type(_expression(one, "type"))) if one else "") == (_said(_type(_expression(other, "type"))) if other else "")
