# Reads the types of C, C++, Java and Rust files: their members, what they extend and what they hold.
# Nothing is compiled or run. Names are looked up by themselves, so a compiler may know better.

from __future__ import annotations

import importlib
import os
import re
from collections import defaultdict
from collections.abc import Hashable, Iterator
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from hypergraph_library.languages import SUFFIXES
from hypergraph_library.more_languages import _BODIES, _declared, _is_function
from hypergraph_library.pieces import _IS_CPP, NoPieces, grammar
from hypergraph_library.python_classes import MOST_BYTES, MOST_FILES, ClassInfo, Member, PythonClasses, _stamp, is_skipped
from hypergraph_library.texts import decode_all

LANGUAGES = ("c", "cpp", "java", "rust")
# No more functions of one file than this stand on its card.
MOST_FUNCTIONS = 60

# Longer lines are cut.
MOST_WORDS = 160
# A name with "std" in front is none of the project.
_STANDARD = re.compile(r"\bstd(::\w+)+")

# Where a type is defined, as far as that can be told without taking the file apart.
_DEFINED = re.compile(r"\b(?:struct|class|union|enum|trait|interface|record|@interface)\s+(\w+)|\}\s*(\w+)\s*(?:,[^;{}]*)?;|\btype\s+(\w+)\s*=")
_WORD = re.compile(r"[A-Za-z_]\w*")


@dataclass
class _Type:
    # A type as its file describes it. Types that are named in it are not looked up yet.
    about: str
    line: int
    end: int
    bases: list[str] = field(default_factory=list)
    # Each attribute with the words of its type.
    fields: list[tuple[Member, str]] = field(default_factory=list)
    methods: list[Member] = field(default_factory=list)
    # The types that the functions of a file take and give.
    uses: list[str] = field(default_factory=list)


@dataclass
class _File:
    # The types of a file, and what is said elsewhere about types: (name, trait, functions).
    types: dict[str, _Type] = field(default_factory=dict)
    more: list[tuple[str, str, list[Member]]] = field(default_factory=list)


# ---- words ----


# Read the words of a node in one line.
def _said(node: Any) -> str:
    return " ".join(node.text.decode("utf-8", errors="replace").split()) if node is not None else ""


# Cut words that nobody reads to the end.
def _cut(words: str) -> str:
    return words if len(words) <= MOST_WORDS else words[: MOST_WORDS - 1] + "…"


# Write a function the way UML does.
def _function(sign: str, name: str, given: list[str], result: str, marks: list[str], line: int) -> Member:
    words = f"{sign} {name}({', '.join(given)})" + (f": {result}" if result not in ("", "void", "()") else "")
    return Member(name, _cut(words) + "".join(f" «{mark}»" for mark in marks), line)


# Write an attribute the way UML does.
def _attribute(sign: str, name: str, kind: str, marks: list[str], line: int) -> tuple[Member, str]:
    return Member(name, _cut(f"{sign} {name}" + (f": {kind}" if kind else "")) + "".join(f" «{mark}»" for mark in marks), line), kind


# Give the line in which a node begins.
def _line(node: Any) -> int:
    return node.start_point[0] + 1


# Go through what stands directly in a node, also inside of conditions, namespaces and templates.
def _inside(node: Any) -> Iterator[Any]:
    for child in node.named_children:
        if child.type.startswith("preproc_if") or child.type in ("preproc_else", "preproc_elif", "linkage_specification", "namespace_definition", "declaration_list", "enum_body_declarations", "mod_item", "template_declaration"):
            yield from _inside(child)
        else:
            yield child


# ---- C and C++ ----

_C_TYPES = {"struct_specifier": "struct", "union_specifier": "union", "enum_specifier": "enum", "class_specifier": ""}


# Write the type of something that is declared: the words before its name, and the signs that belong to the type.
def _c_kind(node: Any, declarator: Any) -> str:
    what = node.child_by_field_name("type")
    constant = "const " if any(child.type == "type_qualifier" and child.text == b"const" for child in node.children) else ""
    base = _said(what)
    if what is not None and what.type in _C_TYPES and _body(what) is not None:
        # A type that is described right here is not written out again.
        base = _said(what.child_by_field_name("name")) or f"{_C_TYPES[what.type]} {{…}}"
    if declarator is not None and _c_head(declarator) is not None and not _is_function(declarator):
        return f"{constant}{base} (*)(…)"
    signs = ""
    while declarator is not None and declarator.type not in ("identifier", "field_identifier", "type_identifier"):
        if declarator.type in ("pointer_declarator", "abstract_pointer_declarator"):
            signs += "*"
        elif declarator.type in ("reference_declarator", "abstract_reference_declarator"):
            signs += "&&" if declarator.text.startswith(b"&&") else "&"
        elif declarator.type == "array_declarator":
            signs += "[]"
        declarator = declarator.child_by_field_name("declarator") or (declarator.named_children[0] if declarator.type == "reference_declarator" and declarator.named_children else None)
    return f"{constant}{base}" + (f" {signs}" if signs.startswith("*") else signs)


# Find the block of a type.
def _body(node: Any) -> Any:
    return next((child for child in node.children if child.type in _BODIES), None)


# Find the part of a declarator that belongs to a function.
def _c_head(declarator: Any) -> Any:
    while declarator is not None and declarator.type != "function_declarator":
        declarator = declarator.child_by_field_name("declarator") or (declarator.named_children[0] if declarator.type == "reference_declarator" and declarator.named_children else None)
    return declarator


# Describe a function of C or C++. Give also the words of all types in its head.
def _c_function(node: Any, sign: str) -> tuple[Member, str]:
    declarator = node.child_by_field_name("declarator")
    head, given, kinds = _c_head(declarator), [], []
    listed = head.child_by_field_name("parameters") if head is not None else None
    # What turns an object into another type has no name but that type.
    name = _said(head.child_by_field_name("declarator")) if head is not None else _said(declarator).partition("(")[0].strip()
    for one in listed.named_children if listed is not None else ():
        if one.type not in ("parameter_declaration", "optional_parameter_declaration", "variadic_parameter"):
            continue
        inner = one.child_by_field_name("declarator")
        named = _declared(inner) if inner is not None else None
        kind = _c_kind(one, inner)
        called = _said(named) if named is not None and named.type == "identifier" else ""
        if kind != "void" or called:
            given.append(f"{called}: {kind}" if called else kind)
            kinds.append(kind)
    # The signs of the result stand before the head.
    result = _c_kind(node, declarator) if node.child_by_field_name("type") is not None else ""
    words = [child.text for child in node.children if child.type in ("storage_class_specifier", "virtual")]
    marks = ["static"] * (b"static" in words and sign != "file") + ["abstract"] * bool(re.search(r"=\s*0\s*;?$", _said(node)))
    # In a file a static function is known only there.
    shown = ("-" if b"static" in words else "+") if sign == "file" else sign
    return _function(shown, name, given, result, marks, _line(node)), " ".join([*kinds, result])


# Take in a type of C or C++ with everything in it.
def _c_type(node: Any, name: str, outer: str, found: _File) -> None:
    body, about = _body(node), _C_TYPES[node.type]
    one = _Type(about, _line(node), node.end_point[0] + 1)
    found.types.setdefault(outer + name, one)
    if about == "enum":
        one.fields = [_attribute("+", _said(child.child_by_field_name("name")), "", [], _line(child)) for child in _inside(body) if child.type == "enumerator"]
        return
    clause = next((child for child in node.children if child.type == "base_class_clause"), None)
    one.bases = [_said(child) for child in clause.named_children if child.type not in ("access_specifier", "virtual", "comment")] if clause is not None else []
    sign = "-" if node.type == "class_specifier" else "+"
    for child in _inside(body):
        if child.type == "access_specifier":
            sign = {"public": "+", "protected": "#"}.get(_said(child), "-")
        elif child.type in _C_TYPES:
            _c_named(child, None, f"{outer}{name}.", found)
        elif child.type in ("field_declaration", "function_definition", "declaration"):
            _c_member(child, sign, one, f"{outer}{name}.", found)
    if any(member.text.endswith("«abstract»") for member in one.methods):
        one.about = "abstract"


# Take in the type that a declaration describes in its own words. Say whether there was one.
def _c_named(node: Any, declarator: Any, outer: str, found: _File) -> bool:
    if node is None or node.type not in _C_TYPES or _body(node) is None:
        return False
    named = node.child_by_field_name("name")
    if named is None and declarator is not None:
        named = _declared(declarator)
    if named is not None:
        _c_type(node, _said(named), outer, found)
    return named is not None


# Take in an attribute or a function of a type.
def _c_member(node: Any, sign: str, one: _Type, outer: str, found: _File) -> None:
    names = node.children_by_field_name("declarator")
    _c_named(node.child_by_field_name("type"), None, outer, found)
    static = ["static"] * any(child.type == "storage_class_specifier" and child.text == b"static" for child in node.children)
    for declarator in names:
        if _is_function(declarator):
            method = _c_function(node, sign)[0]
            # Macros can look like a function without a name.
            one.methods += [method] if method.name[:1] not in ("", "(") else []
        elif _WORD.fullmatch(_said(_declared(declarator))):
            member, _kind = _attribute(sign, _said(_declared(declarator)), _c_kind(node, declarator), static, _line(node))
            one.fields.append((member, _said(node.child_by_field_name("type"))))


# Read a file of C or C++.
def _read_c(root: Any, name: str) -> _File:
    found, own = _File(), _Type("file", 1, root.end_point[0] + 1)
    for node in _inside(root):
        declarator, what = node.child_by_field_name("declarator"), node.child_by_field_name("type")
        if node.type in _C_TYPES:
            _c_named(node, None, "", found)
        elif node.type == "type_definition":
            _c_named(what, declarator, "", found)
        elif node.type == "function_definition" and _c_head(declarator) is not None:
            # What has the name of a class in front belongs to that class, and stands there already.
            if (called := _c_head(declarator).child_by_field_name("declarator")) is not None and called.type in ("identifier", "pointer_declarator"):
                member, kinds = _c_function(node, "file")
                own.methods.append(member)
                own.uses.append(kinds)
        elif node.type == "declaration":
            _c_named(what, None, "", found)
            words = [child.text for child in node.children if child.type == "storage_class_specifier"]
            for one in node.children_by_field_name("declarator"):
                # What is only announced here is told where it is defined.
                if not _is_function(one) and b"extern" not in words and _WORD.fullmatch(_said(_declared(one))):
                    own.fields.append(_attribute("-" if b"static" in words else "+", _said(_declared(one)), _c_kind(node, one), [], _line(node)))
    return _with_functions(found, own, name)


# Add a card for the functions of a file, when it has any.
def _with_functions(found: _File, own: _Type, name: str) -> _File:
    if own.methods:
        rest = len(own.methods) - MOST_FUNCTIONS
        if rest > 0:
            own.methods = [*own.methods[:MOST_FUNCTIONS], Member("…", f"… and {rest} more", own.methods[MOST_FUNCTIONS].line)]
        found.types[name.rpartition("/")[2]] = own
    return found


# ---- Java ----

_JAVA_TYPES = {"class_declaration": "", "interface_declaration": "interface", "enum_declaration": "enum", "record_declaration": "record", "annotation_type_declaration": "annotation"}


# Take in a type of Java with everything in it.
def _java_type(node: Any, outer: str, found: _File, inherited: str = "~") -> None:
    # Read who may use something, and how it is marked.
    def marks_of(one: Any) -> tuple[str, list[str]]:
        words = _said(next((child for child in one.children if child.type == "modifiers"), None)).split()
        sign = next((sign for word, sign in (("public", "+"), ("protected", "#"), ("private", "-")) if word in words), inherited)
        return sign, [word for word in ("static", "abstract") if word in words]

    name = _said(node.child_by_field_name("name"))
    about = _JAVA_TYPES[node.type] or ("abstract" if "abstract" in marks_of(node)[1] else "")
    one = found.types.setdefault(outer + name, _Type(about, _line(node), node.end_point[0] + 1))
    for part in node.children:
        if part.type in ("superclass", "super_interfaces", "extends_interfaces"):
            listed = part.named_children[0] if part.named_children and part.named_children[0].type == "type_list" else part
            one.bases += [_said(child) for child in listed.named_children]
    for given in node.child_by_field_name("parameters").named_children if node.type == "record_declaration" and node.child_by_field_name("parameters") is not None else ():
        if given.type == "formal_parameter":
            one.fields.append(_attribute("+", _said(given.child_by_field_name("name")), _said(given.child_by_field_name("type")), [], _line(given)))
    body = _body(node)
    # What an interface asks for is there for everybody.
    inherited = "+" if about in ("interface", "annotation") else "~"
    for child in _inside(body) if body is not None else ():
        sign, marks = marks_of(child)
        sign = inherited if sign == "~" else sign
        if child.type in _JAVA_TYPES:
            _java_type(child, f"{outer}{name}.", found)
        elif child.type == "enum_constant":
            one.fields.append(_attribute("+", _said(child.child_by_field_name("name")), "", [], _line(child)))
        elif child.type in ("field_declaration", "constant_declaration"):
            for declared in child.children_by_field_name("declarator"):
                one.fields.append(_attribute(sign, _said(declared.child_by_field_name("name")), _said(child.child_by_field_name("type")), marks, _line(child)))
        elif child.type in ("method_declaration", "constructor_declaration") and (listed := child.child_by_field_name("parameters")) is not None:
            given = [f"{_said(part.child_by_field_name('name'))}: {_said(part.child_by_field_name('type'))}" if part.type == "formal_parameter" else _said(part) for part in listed.named_children if "comment" not in part.type]
            one.methods.append(_function(sign, _said(child.child_by_field_name("name")), given, _said(child.child_by_field_name("type")), marks, _line(child)))


# Read a file of Java.
def _read_java(root: Any, _name: str) -> _File:
    found = _File()
    for node in root.named_children:
        if node.type in _JAVA_TYPES:
            _java_type(node, "", found)
    return found


# ---- Rust ----

_RUST_TYPES = {"struct_item": "struct", "enum_item": "enum", "union_item": "union", "trait_item": "trait"}


# Say who may use something in Rust.
def _rust_sign(node: Any) -> str:
    return "+" if any(child.type == "visibility_modifier" for child in node.children) else "-"


# Describe a function of Rust, and give the words of the types in its head.
def _rust_function(node: Any, sign: str, in_type: bool) -> tuple[Member, str]:
    given, itself = [], False
    for one in node.child_by_field_name("parameters").named_children:
        if one.type == "self_parameter" or _said(one).startswith("self:"):
            itself = True
        elif one.type == "parameter":
            given.append(f"{_said(one.child_by_field_name('pattern'))}: {_said(one.child_by_field_name('type'))}")
    result = _said(node.child_by_field_name("return_type"))
    marks = ["static"] * (in_type and not itself)
    return _function(sign, _said(node.child_by_field_name("name")), given, result, marks, _line(node)), " ".join([*given, result])


# Read a file of Rust.
def _read_rust(root: Any, name: str) -> _File:
    found, own = _File(), _Type("file", 1, root.end_point[0] + 1)
    for node in _inside(root):
        body = _body(node)
        if node.type in _RUST_TYPES:
            one = _Type(_RUST_TYPES[node.type], _line(node), node.end_point[0] + 1)
            found.types.setdefault(_said(node.child_by_field_name("name")), one)
            bounds = node.child_by_field_name("bounds")
            one.bases = [_said(child) for child in bounds.named_children if child.type != "lifetime"] if bounds is not None else []
            for child in body.named_children if body is not None else ():
                if child.type == "field_declaration":
                    one.fields.append(_attribute(_rust_sign(child), _said(child.child_by_field_name("name")), _said(child.child_by_field_name("type")), [], _line(child)))
                elif child.type == "enum_variant":
                    inner = child.child_by_field_name("body")
                    member = Member(_said(child.child_by_field_name("name")), f"+ {_said(child)}", _line(child))
                    one.fields.append((member, _said(inner)))
                elif child.type in ("function_signature_item", "function_item"):
                    one.methods.append(_rust_function(child, "+", True)[0])
        elif node.type == "impl_item":
            trait = node.child_by_field_name("trait")
            members = [_rust_function(child, "+" if trait is not None else _rust_sign(child), True)[0] for child in (body.named_children if body is not None else ()) if child.type == "function_item"]
            found.more.append((_bare(_said(node.child_by_field_name("type"))), _said(trait), members))
        elif node.type == "function_item":
            member, kinds = _rust_function(node, _rust_sign(node), False)
            own.methods.append(member)
            own.uses.append(kinds)
        elif node.type in ("static_item", "const_item"):
            own.fields.append(_attribute(_rust_sign(node), _said(node.child_by_field_name("name")), _said(node.child_by_field_name("type")), [], _line(node)))
    return _with_functions(found, own, name)


# Give the last part of a name without what it is made for: "a::Box<T>" is "Box".
def _bare(name: str) -> str:
    return re.split(r"::|\.", name.partition("<")[0].strip("&* "))[-1].strip()


_READERS = {"c": _read_c, "cpp": _read_c, "java": _read_java, "rust": _read_rust}


# Read the types of a text.
def _read(name: str, text: str, language: str) -> _File:
    if language == "c" and name.endswith(".h") and _IS_CPP.search(text):
        language = "cpp"
    parser = importlib.import_module("tree_sitter").Parser(grammar(language))
    return _READERS[language](parser.parse(text.encode("utf-8", errors="replace")).root_node, name)


# ---- all files ----


# Say in which of these languages a file is written, or None.
def program_language(name: str) -> str | None:
    language = SUFFIXES.get(os.path.splitext(name)[1].lower())
    return language if language in LANGUAGES else None


class ProgramClasses:
    # Knows the types of all C, C++, Java and Rust files in a folder and below. A file is read again only when it changed.
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.too_many = False
        self.version = 0
        self._listed: dict[str, Hashable] = {}
        self._texts: dict[str, tuple[Hashable, str]] = {}
        self._files: dict[str, tuple[Hashable, _File]] = {}
        self._answers: dict[str, list[ClassInfo]] = {}
        # In which files a name may be defined.
        self._places: dict[str, list[str]] | None = None
        self._asked = False

    # List all files with their states.
    def _list(self) -> dict[str, Hashable]:
        found: dict[str, Hashable] = {}
        self.too_many = False
        for folder, inside, names in os.walk(self.folder):
            inside[:] = sorted(name for name in inside if not is_skipped(name) and name != "target")
            for name in sorted(names):
                if program_language(name) is None or name.startswith("."):
                    continue
                if len(found) == MOST_FILES:
                    self.too_many = True
                    return found
                path = os.path.join(folder, name)
                found[Path(os.path.relpath(path, self.folder)).as_posix()] = _stamp(Path(path))
        return found

    # Say whether a file came, went or changed since the types were asked for. The same news is told only once.
    def news(self) -> bool:
        if not self._asked:
            return False
        now = self._list()
        if now == self._listed:
            return False
        self._take(now)
        self.version += 1
        return True

    # Know these files from now on, and forget what was said about others.
    def _take(self, listed: dict[str, Hashable]) -> None:
        self._listed, self._places = listed, None
        self._answers.clear()
        for known in (self._texts, self._files):
            for name in [name for name, (stamp, _said) in known.items() if listed.get(name) != stamp]:
                del known[name]

    # Give the words of a file, or nothing when it is no text.
    def _text(self, name: str) -> str:
        if name not in self._texts:
            stamp, text = self._listed[name], ""
            try:
                if stamp is not None and stamp[2] <= MOST_BYTES:
                    text = decode_all((self.folder / name).read_bytes())[0]
            except (OSError, ValueError):
                pass
            self._texts[name] = (stamp, text)
        return self._texts[name][1]

    # Take a file apart.
    def _file(self, name: str) -> _File:
        if name not in self._files:
            try:
                read = _read(name, self._text(name), program_language(name))
            except (NoPieces, RecursionError):
                read = _File()
            self._files[name] = (self._listed[name], read)
        return self._files[name][1]

    # List the types of a file, or of a folder and below, in the order in which they are written.
    def of(self, source: str) -> list[ClassInfo]:
        if not self._asked:
            self._asked = True
            self._take(self._list())
        source = os.path.normpath(source)
        if source not in self._answers:
            inside = [name for name in self._listed if source == "." or name == source or name.startswith(f"{source}/")]
            self._answers[source] = [self._info(name, called, one) for name in inside for called, one in self._file(name).types.items()]
        return self._answers[source]

    # Find the type that a name means in a file, or None when it is none of this project.
    def _resolve(self, file: str, name: str, inside: str = "") -> str | None:
        name, types = _bare(name), self._file(file).types
        if not name:
            return None
        while inside:
            if f"{inside}.{name}" in types:
                return f"{file}:{inside}.{name}"
            inside = inside.rpartition(".")[0]
        if name in types:
            return f"{file}:{name}"
        if self._places is None:
            places = defaultdict(list)
            for one in self._listed:
                for word in {word for match in _DEFINED.finditer(self._text(one)) for word in match.groups() if word}:
                    places[word].append(one)
            self._places = dict(places)
        # C and C++ know each other's types; the others keep to themselves.
        family = lambda one: "c" if program_language(one) == "cpp" else program_language(one)
        able = [one for one in self._places.get(name, ()) if one != file and family(one) == family(file)]
        # The nearest file counts, and headers before other files.
        for one in sorted(able, key=lambda one: (-len(os.path.commonpath([os.path.dirname(one) or ".", os.path.dirname(file) or "."]) if (os.path.dirname(one) and os.path.dirname(file)) else ""), not one.endswith((".h", ".hpp", ".hh")), len(one), one)):
            if name in self._file(one).types:
                return f"{one}:{name}"
        return None

    # List the types of the project that stand in some words.
    def _named(self, file: str, words: str, inside: str) -> Iterator[str]:
        for word in dict.fromkeys(_WORD.findall(_STANDARD.sub("", words))):
            target = self._resolve(file, word, inside)
            if target is not None:
                yield target

    # Describe one type.
    def _info(self, file: str, name: str, one: _Type) -> ClassInfo:
        bases, methods = list(one.bases), list(one.methods)
        if program_language(file) == "rust" and one.about != "file":
            for source in self._listed:
                # What is said about a type stands in its file or in others.
                if program_language(source) == "rust" and (source == file or (name in self._text(source) and self._text(source).find("impl") >= 0)):
                    for target, trait, members in self._file(source).more:
                        if target == name and self._resolve(source, name) == f"{file}:{name}":
                            bases += [trait] if trait else []
                            methods += [member if source == file else replace(member, line=one.line) for member in members]
        found = [(base, self._resolve(file, base, name.rpartition(".")[0])) for base in dict.fromkeys(bases)]
        own = f"{file}:{name}"
        holds = {(member.name, target): None for member, kind in one.fields for target in self._named(file, kind, name)} if one.about != "file" else {}
        uses = {target: None for words in one.uses for target in self._named(file, words, "")}
        return ClassInfo(
            own, file, name, one.line, one.end, one.about, tuple(dict.fromkeys(target for _base, target in found if target is not None)),
            tuple(base for base, target in found if target is None), tuple(member for member, _kind in one.fields), tuple(methods), tuple(holds), tuple(uses),
        )  # fmt: skip


class ProjectClasses:
    # Knows the classes of all languages in a folder. Only those of Python can be changed; they are known by themselves too.
    def __init__(self, folder: Path):
        self.python, self.program = PythonClasses(folder), ProgramClasses(folder)

    # The files that cannot be read right now.
    @property
    def broken(self) -> set[str]:
        return self.python.broken

    # It counts up with every change that a look found.
    @property
    def version(self) -> int:
        return self.python.version + self.program.version

    # List the classes of a file, or of a folder and below.
    def of(self, source: str) -> list[ClassInfo]:
        if source.endswith((".py", ".pyi")):
            return self.python.of(source)
        if program_language(source) is not None:
            return self.program.of(source)
        return [*self.python.of(source), *self.program.of(source)]

    # Say whether something changed on the disk since the last look.
    def news(self) -> bool:
        first, second = self.python.news(), self.program.news()
        return first or second
