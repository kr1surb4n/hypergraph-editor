# Lets programs in any language use the library: they write one line of JSON for each question and read one for each answer.

from __future__ import annotations

import json
import os
import select
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

from hypergraph_library.easy import Hypergraph, Relation
from hypergraph_library.model import Damaged, NotPossible

# How often to look for changes while somebody watches, in seconds.
LOOK_EVERY = 0.3

# What can be asked, and what each question has to say and may say, with the kind of value.
_DOORS: dict[str, tuple[dict[str, type], dict[str, type]]] = {
    "get": ({"relation": str}, {}),
    "find": ({}, {"about": str, "word": str}),
    "things": ({}, {}),
    "groups": ({}, {}),
    "join": ({"things": list, "word": str}, {}),
    "group": ({"name": str, "things": list}, {}),
    "take_out": ({"relation": str}, {}),
    "forget": ({"thing": str}, {}),
    "change": ({}, {"join": list, "take_out": list}),
    "watch": ({}, {}),
}


# Turn a relation into something that every language can read. Everything else stays as it is.
def _plain(answer: Any) -> Any:
    if isinstance(answer, Relation):
        return {"id": answer.id, "word": answer.word, "names": list(answer.names), "ends": list(answer.ends), "sentence": str(answer)}
    return [_plain(one) for one in answer] if isinstance(answer, list) else answer


# Read a question, and refuse what cannot be meant.
def _question(line: str) -> dict[str, Any]:
    try:
        said = json.loads(line)
    except (ValueError, RecursionError):
        raise NotPossible("This is not one line of JSON") from None
    if not isinstance(said, dict):
        raise NotPossible('A question looks like this: {"id": 1, "do": "find", "about": "Paint"}')
    return said


# Check that a question says all it has to, and nothing that nobody understands.
def _checked(said: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    door = said.get("do")
    if not isinstance(door, str) or door not in _DOORS:
        raise NotPossible(f"“do” has to be one of: {', '.join(_DOORS)}")
    needed, possible = _DOORS[door]
    given = {key: value for key, value in said.items() if key not in ("id", "do") and value is not None}
    for key in needed:
        if key not in given:
            raise NotPossible(f"“{door}” needs “{key}”")
    for key, value in given.items():
        kind = {**needed, **possible}.get(key)
        if kind is None:
            raise NotPossible(f"“{door}” does not know “{key}”")
        if not isinstance(value, kind):
            raise NotPossible(f"“{key}” has to be a {'list' if kind is list else 'text'}")
    return door, given


class Talk:
    # One talk about one folder.
    def __init__(self, folder: Path, say: Callable[[dict[str, Any]], None]):
        self._graph, self._say = Hypergraph(folder), say
        self._look: Callable[[], Any] | None = None

    # Answer one line.
    def hear(self, line: str) -> None:
        number = None
        try:
            said = _question(line)
            number = said.get("id")
            door, given = _checked(said)
            if door == "watch":
                self._look = self._graph.look()
                answer = None
            elif door == "join":
                first, *others = given["things"] or [""]
                answer = self._graph.join(first, given["word"], *others)
            elif door == "change" and not all(isinstance(one, list) for one in given.get("join", [])):
                raise NotPossible('“join” looks like this: [["Paint", "waits for", "Buy paint"]]')
            else:
                answer = getattr(self._graph, door)(**given)
            self._say({"id": number, "answer": _plain(answer)})
        except (NotPossible, Damaged, OSError, ValueError) as reason:
            self._say({"id": number, "problem": str(reason)})

    # Tell what changed, when somebody watches.
    def tell(self) -> None:
        if self._look is None:
            return
        try:
            news = self._look()
        except Damaged:
            # Somebody may repair it, so the next look comes.
            return
        if news is not None:
            self._say({"came": _plain(news[0]), "went": _plain(news[1])})


# Give lines as they come, and None whenever nothing came for a while.
def _lines() -> Iterator[str | None]:
    rest, source = b"", sys.stdin.fileno()
    while True:
        if not select.select([source], [], [], LOOK_EVERY)[0]:
            yield None
            continue
        piece = os.read(source, 65536)
        *lines, rest = (rest + piece).split(b"\n") if piece else (rest, b"")
        yield from (line for line in (one.decode("utf-8", errors="replace").strip() for one in lines) if line)
        if not piece:
            return
        yield None


# Write one line at once.
def _write(said: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(said, ensure_ascii=False) + "\n")
    sys.stdout.flush()


# Talk until the other side ends it.
def talk(folder: Path) -> None:
    ours = Talk(folder, _write)
    for line in _lines():
        ours.tell() if line is None else ours.hear(line)
