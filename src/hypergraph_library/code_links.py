# Finds out which files of a project use which others, by reading what they import and include. Nothing of the project is run.

from __future__ import annotations

import ast
import json
import os
import posixpath
import re
import sys
import warnings
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path


from hypergraph_library.python_classes import MOST_BYTES, is_skipped
from hypergraph_library.whole import BETWEEN, Joined, Named, Whole

# How the id of a file begins.
FILE_ID = "fs:"
# How the id of an arrow begins that was made from code.
FROM_CODE = "code:"
# The word on every connection that is found in code.
USES = "uses"
# So many files are read at most.
MOST_FILES = 20_000
# Which language a file is written in, by the end of its name.
LANGUAGES = {
    **dict.fromkeys((".py", ".pyw", ".pyi"), "Python"), **dict.fromkeys((".c", ".h"), "C"),
    **dict.fromkeys((".cc", ".cpp", ".cxx", ".c++", ".hh", ".hpp", ".hxx", ".h++", ".inl", ".ipp", ".tpp"), "C++"),
    **dict.fromkeys((".php", ".phtml", ".inc"), "PHP"), **dict.fromkeys((".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".mts"), "JavaScript"),
}  # fmt: skip
# Folders with the work of others, or with what a compiler made.
_FOREIGN = {"vendor", "node_modules", "bower_components", "site-packages", "CMakeFiles"}

# The headers of C itself and of Unix. In <> they mean those of the system.
_SYSTEM = {f"{name}.h" for name in (
    "assert complex ctype errno fenv float inttypes iso646 limits locale math setjmp signal stdalign stdarg stdatomic stdbool stddef stdint stdio stdlib "
    "stdnoreturn string tgmath threads time uchar wchar wctype aio cpio dirent dlfcn fcntl fmtmsg fnmatch ftw glob grp iconv langinfo libgen malloc memory "
    "monetary mqueue ndbm netdb nl_types poll pthread pwd regex sched search semaphore spawn strings stropts syslog tar termios termio termcap trace ulimit "
    "unistd utime utmpx utmp values wordexp windows curses ncurses getopt features alloca"
).split()}  # fmt: skip

# Texts in quotes stay, so that a sign of a comment inside them is not taken for one.
_QUOTED = r""""(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'"""
_COMMENTS = re.compile(rf"({_QUOTED})|//[^\n]*|/\*.*?(?:\*/|\Z)", re.S)
_PHP_COMMENTS = re.compile(rf"({_QUOTED})|//[^\n]*|#(?!\[)[^\n]*|/\*.*?(?:\*/|\Z)", re.S)
_INCLUDE = re.compile(r'^[ \t]*#[ \t]*(?:include|include_next|import)[ \t]*(?:"([^"\n]+)"|<([^>\n]+)>)', re.M)
_PHP_PARTS = re.compile(r"<\?(?:php|=)(.*?)(?:\?>|\Z)", re.S | re.I)
_PHP_INCLUDE = re.compile(r"""\b(?:require|include)(?:_once)?\b\s*\(?\s*([^;]*?)(['"])([^'"\n]+)\2\s*\)?\s*;""", re.I)
_PHP_USE = re.compile(r"^\s*use\s+(?!\()(?:(function|const)\s+)?([\\\w]+)\s*(?:\{([^}]*)\}|((?:\s+as\s+\w+)?(?:\s*,\s*[\\\w]+(?:\s+as\s+\w+)?)*))\s*;", re.M | re.I)
_PHP_NAMESPACE = re.compile(r"^\s*namespace\s+([\\\w]+)\s*[;{]", re.M | re.I)
_PHP_CLASS = re.compile(r"^\s*(?:(?:abstract|final|readonly)\s+)*(?:class|interface|trait|enum)\s+(\w+)", re.M | re.I)
_PHP_NAMED = re.compile(r"(?<![\w$>\\:])(\\?[A-Za-z_]\w*(?:\\\w+)*)(?=\s*(?:::|\s\$|\(|,|\{|\)|;|\|))")
_JS = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(?\s*|\brequire\s*\(\s*)(['"])([^'"\n]+)\1""")
_JS_ENDS = ("", ".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs", ".mts", "/index.js", "/index.ts", "/index.tsx")


@dataclass
class CodeLinks:
    # What was found: the language of each file, who uses whom, what comes from outside, and what could not be read or found.
    files: dict[str, str] = field(default_factory=dict)
    uses: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    outside: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    lost: list[tuple[str, str]] = field(default_factory=list)
    broken: list[str] = field(default_factory=list)
    too_many: bool = False

    # List all connections in a fixed order.
    def pairs(self) -> list[tuple[str, str]]:
        return [(one, other) for one in sorted(self.uses) for other in sorted(self.uses[one])]

    # Note that a file uses another one. That a file uses itself says nothing.
    def join(self, one: str, other: str) -> None:
        if one != other:
            self.uses[one].add(other)


# List the files of a project that hold code.
def _files_of(top: Path) -> Iterator[str]:
    for folder, below, names in os.walk(top):
        below[:] = sorted(name for name in below if not is_skipped(name) and name not in _FOREIGN)
        place = os.path.relpath(folder, top)
        for name in sorted(names):
            if not name.startswith(".") and os.path.splitext(name)[1].lower() in LANGUAGES:
                yield name if place == "." else posixpath.join(*Path(place).parts, name)


# Read a file as text, or give None when it is too big or not to be read.
def _text(path: Path) -> str | None:
    try:
        if not path.is_file() or path.stat().st_size > MOST_BYTES:
            return None
        return path.read_bytes().decode("utf-8-sig", errors="replace")
    except OSError:
        return None


# Say how many folders two files share from the top.
def _nearness(one: str, other: str) -> int:
    shared = 0
    for a, b in zip(one.split("/")[:-1], other.split("/")[:-1]):
        if a != b:
            break
        shared += 1
    return shared


# Of several files that could be meant, take the nearest; of equally near ones the least deep.
def _nearest(asking: str, found: Iterable[str]) -> str | None:
    return min(found, key=lambda one: (-_nearness(asking, one), one.count("/"), one), default=None)


# ---- Python ----


class _Modules:
    # Knows under which names the Python files of a project can be imported.
    def __init__(self, files: Iterable[str], above: tuple[str, ...] = ()):
        files = [name for name in files if LANGUAGES[posixpath.splitext(name)[1].lower()] == "Python"]
        packages = {posixpath.dirname(name) for name in files if posixpath.basename(name) == "__init__.py"}
        # Each module by every name it can have, together with the folder from which it has this name.
        self.named: dict[str, list[tuple[str, str]]] = defaultdict(list)
        self.at: dict[str, str] = {}
        for name in files:
            parts = posixpath.splitext(name)[0].split("/")
            if parts[-1] == "__init__":
                parts.pop()
            self.at.setdefault("/".join(parts), name)
            # The folder that was opened may itself be a part of a bigger package.
            for start in range(len(above)):
                self.named[".".join([*above[start:], *parts])].append(("", name))
            for start in range(len(parts)):
                root = "/".join(parts[:start])
                # What lies in a package is imported through it. The top itself may be one.
                if root not in packages or not root:
                    self.named[".".join(parts[start:])].append((root, name))

    # Find the file of a module that a file asks for by its whole name.
    def find(self, module: str, asking: str) -> str | None:
        own = module.split(".")[0] in sys.stdlib_module_names
        above = posixpath.dirname(asking)
        fitting = [
            name for root, name in self.named.get(module, ())
            # A name of Python itself means a file of the project only when that lies right beside.
            if not own or root == above
        ]  # fmt: skip
        return _nearest(asking, fitting)


# Say in which packages a folder lies, from the outermost to itself.
def _packages_above(top: Path) -> tuple[str, ...]:
    names, folder = [], top.resolve()
    while (folder / "__init__.py").is_file() and folder != folder.parent:
        names.append(folder.name)
        folder = folder.parent
    return tuple(reversed(names))


# Read what a Python file imports.
def _read_python(links: CodeLinks, modules: _Modules, name: str, text: str) -> None:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        links.broken.append(name)
        return
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for one in node.names:
                # Of a.b.c, the innermost part that is here is what is used.
                parts = one.name.split(".")
                found = next((file for end in range(len(parts), 0, -1) if (file := modules.find(".".join(parts[:end]), name))), None)
                links.join(name, found) if found else links.outside[name].add(parts[0])
        elif isinstance(node, ast.ImportFrom):
            _python_from(links, modules, name, node)


# Read one “from … import …”.
def _python_from(links: CodeLinks, modules: _Modules, name: str, node: ast.ImportFrom) -> None:
    if node.level:
        # Dots count folders upwards, starting with the one of the file.
        folder = name.split("/")[:-1]
        if node.level - 1 > len(folder):
            return
        folder = folder[: len(folder) - (node.level - 1)]
        base = "/".join([*folder, *(node.module or "").split(".")]).rstrip("/")
        inner, own = (lambda word: modules.at.get(f"{base}/{word}".lstrip("/"))), modules.at.get(base)
    else:
        module = node.module or ""
        inner, own = (lambda word: modules.find(f"{module}.{word}", name)), modules.find(module, name)
    found = [inner(one.name) for one in node.names]
    for file in filter(None, found):
        links.join(name, file)
    # What is no module itself is written in the one that was asked.
    if None in found:
        if own is not None:
            links.join(name, own)
        elif not node.level and not any(found):
            links.outside[name].add((node.module or "").split(".")[0])
        elif node.level and node.module:
            links.lost.append((name, "." * node.level + node.module))


# ---- C and C++ ----


# Read what a C or C++ file includes.
def _read_c(links: CodeLinks, ends: dict[str, list[str]], way: str, name: str, text: str) -> None:
    text = _COMMENTS.sub(lambda match: match[1] or " ", text)
    for match in _INCLUDE.finditer(text):
        quoted, wanted = match[1] is not None, posixpath.normpath((match[1] or match[2]).strip().replace("\\", "/"))
        beside = posixpath.normpath(posixpath.join(posixpath.dirname(name), wanted))
        if quoted and beside in links.files:
            links.join(name, beside)
            continue
        # The folders for headers are only known to the compiler, so the end of the path has to tell.
        wanted = wanted.lstrip("./")
        # The way to the opened folder counts too, because that may lie inside the project.
        found = [one for one in ends.get(posixpath.basename(wanted), ()) if f"{way}/{one}".endswith(f"/{wanted}")]
        if not quoted and wanted in _SYSTEM:
            # A project may have a file of this name too, but the one of the system is meant.
            found = []
        file = _nearest(name, found)
        if file is not None:
            links.join(name, file)
        elif quoted:
            links.lost.append((name, wanted))
        else:
            links.outside[name].add(wanted.split("/")[0])


# ---- PHP ----


@dataclass
class _Php:
    # One PHP file: its words without comments, its namespace, and the classes it makes.
    text: str
    space: str
    classes: list[str]


# Take a PHP file apart as far as it is needed here.
def _open_php(text: str) -> _Php:
    text = "\n".join(match[1] for match in _PHP_PARTS.finditer(text))
    text = _PHP_COMMENTS.sub(lambda match: match[1] or " ", text)
    space = _PHP_NAMESPACE.search(text)
    space = space[1].strip("\\") if space else ""
    return _Php(text, space, [f"{space}\\{one}".strip("\\") for one in _PHP_CLASS.findall(text)])


# Read which files and classes a PHP file uses. PHP does not tell big from small letters in the names of classes.
def _read_php(links: CodeLinks, classes: dict[str, list[str]], ends: dict[str, list[str]], name: str, php: _Php) -> None:
    for before, _quote, wanted in _PHP_INCLUDE.findall(php.text):
        ups = len(re.findall(r"\bdirname\b", before, re.I)) - ("__FILE__" in before)
        place = posixpath.join(posixpath.dirname(name), *[".."] * max(0, ups), wanted.lstrip("/"))
        place, end = posixpath.normpath(place), posixpath.normpath(wanted.lstrip("./"))
        found = [place] if place in links.files else [one for one in ends.get(posixpath.basename(end), ()) if one == end or one.endswith(f"/{end}")]
        file = _nearest(name, found)
        links.join(name, file) if file else links.lost.append((name, wanted))
    short: dict[str, str] = {}
    for kind, first, inner, more in _PHP_USE.findall(php.text):
        listed = [f"{first.rstrip(chr(92))}\\{one.strip()}" for one in inner.split(",") if one.strip()] if inner else [f"{first}{more}".split(",")[0], *more.split(",")[1:]]
        for one in listed if not kind else ():
            words = re.split(r"\s+as\s+", one.strip(), flags=re.I)
            whole = words[0].strip().strip("\\")
            short[words[-1].strip().split("\\")[-1].casefold()] = whole
            file = _nearest(name, classes.get(whole.casefold(), ()))
            if file is not None:
                links.join(name, file)
            elif "\\" in whole and whole.casefold() not in classes:
                links.outside[name].add(whole.split("\\")[0])
    # Without their quotes, so that a word in a text is not taken for a class.
    bare = re.sub(_QUOTED, "''", _PHP_USE.sub(" ", php.text))
    for word in set(_PHP_NAMED.findall(bare)) | {one.strip() for part in re.findall(r"\b(?:extends|implements|new|instanceof)\s+([\\\w\s,]+?)(?=\s+implements\b|[^\\\w\s,]|\Z)", bare, re.I) for one in part.split(",")}:
        first, _sign, rest = word.partition("\\")
        if word.startswith("\\"):
            whole = word.strip("\\")
        elif first.casefold() in short:
            whole = f"{short[first.casefold()]}\\{rest}".strip("\\")
        else:
            whole = f"{php.space}\\{word}".strip("\\")
        file = _nearest(name, classes.get(whole.casefold(), ()))
        if file is not None:
            links.join(name, file)


# ---- JavaScript ----


# Read which files a script imports. Names without a path are packages of others.
def _read_script(links: CodeLinks, name: str, text: str) -> None:
    text = _COMMENTS.sub(lambda match: match[1] or " ", text)
    for _quote, wanted in _JS.findall(text):
        if not wanted.startswith("."):
            links.outside[name].add("/".join(wanted.split("/")[: 2 if wanted.startswith("@") else 1]))
            continue
        place = posixpath.normpath(posixpath.join(posixpath.dirname(name), wanted))
        # TypeScript asks for the .js that will be made of a .ts.
        tries = [place + end for end in _JS_ENDS] + [re.sub(r"\.js(x?)$", r".ts\1", place)]
        file = next((one for one in tries if one in links.files), None)
        if file is not None:
            links.join(name, file)
        elif posixpath.splitext(place)[1].lower() in ("", *LANGUAGES):
            links.lost.append((name, wanted))


# ---- all together ----


# Find out how the files of a project use each other.
def links_in(top: Path | str) -> CodeLinks:
    top, links = Path(top), CodeLinks()
    for name in _files_of(top):
        if len(links.files) == MOST_FILES:
            links.too_many = True
            break
        links.files[name] = LANGUAGES[posixpath.splitext(name)[1].lower()]
    modules, ends, way = _Modules(links.files, _packages_above(top)), defaultdict(list), top.resolve().as_posix()
    for name in links.files:
        ends[posixpath.basename(name)].append(name)
    scripts: dict[str, _Php] = {}
    readers: dict[str, Callable[[str, str], None]] = {
        "Python": lambda name, text: _read_python(links, modules, name, text),
        "C": lambda name, text: _read_c(links, ends, way, name, text),
        "C++": lambda name, text: _read_c(links, ends, way, name, text),
        "JavaScript": lambda name, text: _read_script(links, name, text),
        "PHP": lambda name, text: scripts.__setitem__(name, _open_php(text)),
    }
    for name, language in links.files.items():
        text = _text(top / name)
        if text is None:
            links.broken.append(name)
        else:
            readers[language](name, text)
    # Which file makes which class of PHP is only known when all were read.
    classes: dict[str, list[str]] = defaultdict(list)
    for name, php in scripts.items():
        for one in php.classes:
            classes[one.casefold()].append(name)
    for name, php in scripts.items():
        _read_php(links, classes, ends, name, php)
    return links


# Give the id that a file below a folder has in its hypergraph.
def id_of(name: str) -> str:
    folder, _sign, own = name.rpartition("/")
    return f"{folder}{BETWEEN}{FILE_ID}{own}" if folder else f"{FILE_ID}{own}"


# Add the connections of the code to a hypergraph. What is joined there already in this way is not joined twice.
def with_code(whole: Whole, links: CodeLinks) -> Whole:
    # Arrows that were made from code earlier may be old, and those between folders say the same once more.
    things, edges = dict(whole.things), {name: edge for name, edge in whole.edges.items() if not name.rpartition(BETWEEN)[2].startswith(FROM_CODE)}
    known = {edge.ends for edge in edges.values() if edge.label == USES}
    for one, other in links.pairs():
        ends = (id_of(one), id_of(other))
        if ends not in known:
            edges[f"{FROM_CODE}{one}|{other}"] = Joined(USES, "relation", ends)
        for name, id in zip((one, other), ends):
            things.setdefault(id, Named(name, "file"))
    return Whole(things, edges, whole.damaged)


# Find circles: files that need each other, directly or through others. The biggest comes first.
def circles(uses: dict[str, set[str]]) -> list[list[str]]:
    # This is Tarjan's way to find them, with a list instead of calls, because chains can be long.
    order: dict[str, int] = {}
    low: dict[str, int] = {}
    path: list[str] = []
    waiting: set[str] = set()
    found = []
    for start in sorted(uses):
        if start in order:
            continue
        steps = [(start, iter(sorted(uses[start])))]
        order[start] = low[start] = len(order)
        path.append(start)
        waiting.add(start)
        while steps:
            name, others = steps[-1]
            for other in others:
                if other not in order:
                    order[other] = low[other] = len(order)
                    path.append(other)
                    waiting.add(other)
                    steps.append((other, iter(sorted(uses.get(other, ())))))
                    break
                if other in waiting:
                    low[name] = min(low[name], order[other])
            else:
                steps.pop()
                if steps:
                    low[steps[-1][0]] = min(low[steps[-1][0]], low[name])
                if low[name] == order[name]:
                    place = path.index(name)
                    circle, path[place:] = path[place:], []
                    waiting.difference_update(circle)
                    if len(circle) > 1:
                        found.append(sorted(circle))
    return sorted(found, key=lambda one: (-len(one), one))


# Bring some names into one line.
def _some(names: list[str], most: int = 6) -> str:
    return ", ".join(names[:most]) + (f" and {len(names) - most} more" if len(names) > most else "")


# Say in plain sentences what stands out in the code. Each has a kind, its words, and the ids of its files.
def sentences(links: CodeLinks) -> list[tuple[str, str, tuple[str, ...]]]:
    if not links.files:
        return []
    kinds = Counter(links.files.values())
    pairs = links.pairs()
    said = [("code", f"The code: {len(links.files)} files ({', '.join(f'{count} {kind}' for kind, count in kinds.most_common())}) with {len(pairs)} connection{'s' if len(pairs) != 1 else ''}.", ())]
    if links.too_many:
        said.append(("code", f"Only the first {MOST_FILES} files were read.", ()))
    used = Counter(other for _one, other in pairs)
    most = [(name, count) for name, count in used.most_common(5) if count > 1]
    if most:
        said.append(("used", f"Most used, so a change there reaches far: {', '.join(f'{name} (by {count})' for name, count in most)}.", tuple(id_of(name) for name, _count in most)))
    needy = sorted(((len(others), name) for name, others in links.uses.items() if len(others) > 4), key=lambda one: (-one[0], one[1]))[:3]
    if needy:
        said.append(("needy", f"Uses the most others: {', '.join(f'{name} ({count})' for count, name in needy)}.", tuple(id_of(name) for _count, name in needy)))
    found = circles(links.uses)
    for circle in found[:4]:
        said.append(("circle", f"These {len(circle)} files need each other in a circle: {_some(circle)}.", tuple(map(id_of, circle))))
    if len(found) > 4:
        said.append(("circle", f"There are {len(found) - 4} more circles.", ()))
    alone = sorted(name for name in links.files if not links.uses.get(name) and name not in used and name not in links.broken)
    if alone and pairs:
        said.append(("alone", f"{len(alone)} files are connected to no other: {_some(alone)}.", tuple(map(id_of, alone[:50]))))
    foreign = Counter(one for names in links.outside.values() for one in names if one not in sys.stdlib_module_names)
    if foreign:
        said.append(("outside", f"From outside the project, most used: {', '.join(f'{name} ({count})' for name, count in foreign.most_common(8))}.", ()))
    if links.lost:
        said.append(("lost", f"Asked for, but not in this folder ({len(links.lost)}): {_some([f'{wanted} (in {name})' for name, wanted in links.lost], 3)}.", tuple(dict.fromkeys(id_of(name) for name, _wanted in links.lost[:20]))))
    if links.broken:
        said.append(("broken", f"{len(links.broken)} file{'s' if len(links.broken) != 1 else ''} could not be read: {_some(links.broken)}.", tuple(map(id_of, links.broken[:20]))))
    return said


# Answer the editor: read which folder it asks about, and write who uses whom.
def run() -> int:
    links = links_in(Path(json.load(sys.stdin)["below"]))
    json.dump({"pairs": links.pairs(), "files": len(links.files), "too_many": links.too_many, "broken": len(links.broken)}, sys.stdout)
    return 0


# Run when it is started as a program.
if __name__ == "__main__":
    raise SystemExit(run())
