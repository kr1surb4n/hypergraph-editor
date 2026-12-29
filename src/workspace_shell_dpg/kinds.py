# Kinds of arrows: how the arrows with one word look, what the roles of their ends are, and a filter that comes with them.
# No window code here.

from __future__ import annotations

import errno
import re
from dataclasses import dataclass
from pathlib import Path

from hypergraph_library import Kind, Library
from hypergraph_library.library import folders_above
from hypergraph_library.model import Damaged, word_key
from workspace_shell_dpg.class_cards import LOOKS, OF_CODE
from workspace_shell_dpg.across import changing
from workspace_shell_dpg.flow import is_pipe_word
from workspace_shell_dpg.names import relation_size
from workspace_shell_dpg.relations import relation_text
from workspace_shell_dpg.scene import Scene

# What can be chosen. The first one is the usual look.
LINES = ("solid", "dashed", "dotted", "thick")
HEADS = ("filled", "open", "hollow", "diamond", "none")

# Colours to choose from by name. Any other can be written as #rrggbb.
COLORS = {
    "usual": "", "red": "#e85c5c", "orange": "#f0a050", "yellow": "#e6d060", "green": "#6ec878",
    "teal": "#58bcb2", "blue": "#68a0f0", "violet": "#ba92e6", "grey": "#a0a4b0",
}


# Say whether something is a colour written as #rrggbb.
def is_color(code: object) -> bool:
    return isinstance(code, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", code) is not None


# Read a colour written as #rrggbb, or give None for the usual one and for what is no colour.
def color_of(kind: Kind | None) -> tuple[int, int, int, int] | None:
    if kind is None or not re.fullmatch(r"#[0-9a-fA-F]{6}", kind.color):
        return None
    return (*bytes.fromhex(kind.color[1:]), 255)


# List the kinds that hold in a folder by their word. What cannot be read has nothing to say.
def kinds_around(folder: Path) -> dict[str, Kind]:
    found: dict[str, Kind] = {}
    for place in (Path(folder), *folders_above(Path(folder))):
        try:
            for kind in Library(place).kinds():
                # The nearest folder decides.
                found.setdefault(kind.key, kind)
        except Damaged:
            continue
    return found


# Tell every relation of a canvas its kind. The look is never saved with the relation.
def dress(scene: Scene, kinds: dict[str, Kind]) -> None:
    for card in scene.everything():
        if card.ends is not None:
            # An arrow that the code asks for looks as UML wants it, whatever its word is.
            card.arrow = LOOKS[card.extra[OF_CODE]] if OF_CODE in card.extra else kinds.get(word_key(card.label))
            # A filter that comes with the kind stands on the arrow too, and needs room.
            card.w, card.h = relation_size(relation_text(card))


# Bring what was typed for a filter into the form of a pipe: nothing, or a command behind a line.
def filter_from(text: str) -> str:
    words = text.strip()
    return words if not words or words.startswith("|") else f"| {words}"


# Say what is wrong with a kind, or None when it can be used.
def kind_problem(kind: Kind) -> str | None:
    if not kind.key:
        return "Give the word that stands on the arrow"
    if kind.color and color_of(kind) is None:
        return "A colour is # and six signs from 0 to f, such as #68a0f0"
    if kind.filter and is_pipe_word(kind.word):
        return "A word that begins with | is a filter already"
    if kind.filter and not is_pipe_word(kind.filter):
        return "A filter begins with one |, such as | sort"
    return None


# Say in one line how a kind looks and where it is kept.
def describe(kind: Kind, folder: Path) -> str:
    color = next((name for name, code in COLORS.items() if code == kind.color), kind.color)
    parts = [kind.line, f"{kind.head} head" if kind.head != "none" else "no head", *([color] if kind.color else [])]
    parts += [", ".join(kind.roles)] * bool(kind.roles) + [kind.filter] * bool(kind.filter)
    where = "" if kind.folder in (None, folder) else f"  (from {place_name(kind.folder)})"
    return f"{kind.word}: {' · '.join(parts)}{where}"


# Name the place for which a kind holds.
def place_name(folder: Path) -> str:
    return "everywhere" if folder == Path.home().resolve() else folder.name or str(folder)


@dataclass
class KindStep:
    # One change of a kind in the library of some folder, which can be taken back.
    home: Path
    before: Kind | None
    after: Kind | None

    # Names of files say nothing about kinds.
    def renamed(self, names: dict[str, str]) -> KindStep:
        return self

    # Put one side in place of the other, but only when nobody changed the kind since.
    def _swap(self, expected: Kind | None, wanted: Kind | None) -> None:
        with changing(self.home) as library:
            key = (expected or wanted).key
            if next((one for one in library.kinds() if one.key == key), None) != expected:
                raise OSError(errno.ESTALE, "this kind of arrow was changed somewhere else in the meantime")
            library.change(kinds=[wanted] if wanted else [], drop_kinds=[] if wanted else [key])

    # Make the change.
    def do(self) -> None:
        self._swap(self.before, self.after)

    # Take it back.
    def undo(self) -> None:
        self._swap(self.after, self.before)
