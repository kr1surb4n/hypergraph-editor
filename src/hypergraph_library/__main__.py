"""The library as a command: get, find, watch and change what a folder keeps about its things and relations."""

from __future__ import annotations

import argparse
import os
import select
import signal
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from hypergraph_library.changing import Changes
from hypergraph_library.library import Library, folders_above
from hypergraph_library.lines import ALL, as_lines, differences, records_in
from hypergraph_library.model import Damaged, NotPossible, word_key
from hypergraph_library.talking import talk

# How often to look for changes, in milliseconds.
LOOK_EVERY = 500

# When nothing more comes for this long, in seconds, what came until then belongs together.
PAUSE = 0.2


# Say something at once, not only when much has gathered.
def _say(text: str) -> None:
    sys.stdout.write(text)
    sys.stdout.flush()


# Say what went wrong, without holding anything up.
def _complain(reason: object) -> None:
    print(f"hypergraph: {reason}", file=sys.stderr, flush=True)


# Collect what was asked for.
def _records(given: argparse.Namespace) -> list[dict[str, Any]]:
    if given.command == "get":
        return records_in(given.folder, groups=True)
    return records_in(given.folder, given.about, given.word, given.above)


# Say relations as sentences for people.
def _say_words(given: argparse.Namespace) -> None:
    asked = {one["edge"] for one in _records(given) if "edge" in one and "node" not in one}
    for one in Library(given.folder).find(above=given.above):
        name = one.relation_id if one.folder == given.folder else f"{os.path.relpath(one.folder, given.folder)}//{one.relation_id}"
        if name in asked and (given.word is None or word_key(one.label) == word_key(given.word)):
            _say(f"{one.sentence(given.folder)}\n")


# Say everything, and then every change, until nobody listens any more.
def _watch(given: argparse.Namespace) -> None:
    folders = [given.folder, *(folders_above(given.folder) if given.above else ())]
    watches = [Library(folder).watch() for folder in folders]
    known: list[dict[str, Any]] = []
    listener = select.poll()
    # This asks only whether the other side is still there.
    listener.register(sys.stdout.fileno(), 0)
    first = True
    while True:
        # Every watch has to be asked, or a change would be told twice.
        if any([watch.changed() for watch in watches]) or first:
            try:
                now = _records(given)
                news = differences(known, now)
                if news or first:
                    _say(as_lines([*news, ALL]))
                known, first = now, False
            except Damaged as error:
                # Somebody may repair it, so this goes on.
                _complain(error)
                first = False
        if listener.poll(LOOK_EVERY):
            return


# Read lines as they come, those that come together at once. The last ones may still be unfinished.
def _batches() -> Iterator[list[str]]:
    rest, ready, source = b"", [], sys.stdin.fileno()
    while True:
        if ready and not select.select([source], [], [], PAUSE)[0]:
            yield ready
            ready = []
        piece = os.read(source, 65536)
        *lines, rest = (rest + piece).split(b"\n") if piece else (rest, b"")
        ready += [line for line in (one.decode("utf-8", errors="replace").strip() for one in lines) if line]
        if not piece:
            yield ready
            return


# Write what lines say into the library. Give 1 when something was refused.
def _change(folder: Path) -> int:
    code = 0
    for lines in _batches():
        changes = Changes(folder)
        reasons = [reason for reason in map(changes.read, lines) if reason is not None]
        try:
            done, more = changes.write()
            reasons += more
            _say("".join(f"{one}\n" for one in done))
        except (NotPossible, Damaged, OSError) as error:
            reasons.append(f"nothing was changed: {error}")
        for reason in reasons:
            _complain(reason)
            code = 1
    return code


# List the pieces of a file: the line, and what stands there, those inside others moved in.
def _say_pieces(path: Path) -> int:
    # Only this command needs the parsers.
    from hypergraph_library.pieces import NoPieces, open_pieces

    try:
        found = open_pieces(path)
    except NoPieces as error:
        _complain(error)
        return 1
    for piece in found.all():
        _say(f"{piece.line:6}  {'  ' * piece.depth}{piece.kind} {piece.name}".rstrip() + "\n")
    for line in found.broken:
        _complain(f"line {line} of “{path.name}” is not understood")
    return 0


# Say what stands out, one sentence on each line. Give 1 when the libraries for it are not there.
def _say_findings(given: argparse.Namespace) -> int:
    # Only this command needs them, and they are big.
    from hypergraph_library.analysis import analyse, analyse_with_code
    from hypergraph_library.whole import whole_of

    whole = whole_of(given.folder, below=not given.here)
    for name in whole.damaged:
        _complain(f"the library of “{name}” cannot be read and was left out")
    try:
        _say("".join(f"{one.words}\n" for one in (analyse(whole) if given.here else analyse_with_code(whole, given.folder))))
    except NotPossible as reason:
        _complain(reason)
        return 1
    return 0


# Describe the commands.
def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hypergraph", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, words in (
        ("get", "say all relations and groups of a folder as lines"),
        ("find", "say relations as lines"),
        ("watch", "say relations as lines, and then every change"),
        ("change", "read lines and write what they say into the library"),
    ):
        command = commands.add_parser(name, help=words, description=words)
        command.add_argument("folder", nargs="?", default=".", type=Path, help="this folder when left out")
        if name in ("find", "watch"):
            command.add_argument("--about", metavar="THING", help="only relations of this file, note or id")
            command.add_argument("--word", help="only relations with this word")
            command.add_argument("--above", action="store_true", help="also those from the folders above")
        if name == "find":
            command.add_argument("--words", action="store_true", help="sentences for people instead of lines")
    words = "talk with a program in any language: one line of JSON for a question, one for the answer"
    command = commands.add_parser("talk", help=words, description=words)
    command.add_argument("folder", nargs="?", default=".", type=Path, help="this folder when left out")
    words = "say in plain words how the code of a folder is connected (Python, C, C++, PHP, JavaScript), and what stands out among its relations"
    command = commands.add_parser("analyse", help=words, description=words)
    command.add_argument("folder", nargs="?", default=".", type=Path, help="this folder when left out")
    command.add_argument("--here", action="store_true", help="leave the folders below out, and the code")
    words = "keep the library of a folder in a database, which stays fast when it is big, or as readable text"
    command = commands.add_parser("store", help=words, description=words)
    command.add_argument("kind", choices=("database", "text"))
    command.add_argument("folder", nargs="?", default=".", type=Path, help="this folder when left out")
    command = commands.add_parser("pieces", help="list the pieces of a file", description="list the pieces of a file, each with its line")
    command.add_argument("file", type=Path)
    return parser


# Do what the command line asks for.
def run() -> int:
    given = _parser().parse_args()
    # Whoever stops reading ends this without a word, as with other commands.
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    if given.command == "pieces":
        return _say_pieces(given.file)
    given.folder = given.folder.resolve()
    if not given.folder.is_dir():
        _complain(f"there is no folder “{given.folder}”")
        return 1
    try:
        if given.command == "talk":
            talk(given.folder)
            return 0
        if given.command == "store":
            library = Library(given.folder)
            kept, count = library.keep_in(given.kind), len(library.edges())
            _say(f"{count} relation{'s' if count != 1 else ''} and groups in the {given.kind} {library.path}\n" + (f"the old file is kept: {kept}\n" if kept else ""))
            return 0
        if given.command == "analyse":
            return _say_findings(given)
        if given.command == "change":
            return _change(given.folder)
        if given.command == "watch":
            _watch(given)
        elif given.command == "find" and given.words:
            _say_words(given)
        else:
            _say(as_lines(_records(given)))
    except Damaged as error:
        _complain(error)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


# Run when this package is started as a program.
if __name__ == "__main__":
    raise SystemExit(run())
