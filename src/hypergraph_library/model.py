# The words of the library: things, what joins them, and sentences about that.

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# A thing is known everywhere by the folder it lives in and its id there.
Address = tuple[Path, str]

RELATION, GROUP = "relation", "group"


class NotPossible(ValueError):
    # Says in plain words why a change cannot be made.
    pass


class Damaged(ValueError):
    # Says in plain words why the saved library cannot be read.
    pass


@dataclass(frozen=True)
class Edge:
    # Something that joins any number of things: a relation its ends, the subject first; a group its members.
    id: str
    kind: str
    label: str
    joins: tuple[str, ...]
    # The values a group carries for what is inside.
    values: dict[str, str] | None = None
    # Fields this version does not know.
    extra: dict[str, Any] = field(default_factory=dict)
    # Whether it only shows what some program said, so that nobody takes it for something this folder says itself.
    copy: bool = False


@dataclass(frozen=True)
class Thing:
    # What a joined thing is called, so that a relation can be read without opening anything else.
    id: str
    kind: str
    name: str
    # For a link: the folder where the thing really lives, seen from here, and its id there.
    canvas: str | None = None
    element: str | None = None


# Bring a word into the form by which it is compared: capitals and extra spaces do not count.
def word_key(word: str) -> str:
    return " ".join(word.split()).casefold()


@dataclass(frozen=True)
class Kind:
    # What all relations with one word have in common. How the names of lines, heads and colours look is up to a program.
    word: str
    line: str = "solid"
    head: str = "filled"
    # Written as #rrggbb; nothing means the usual one.
    color: str = ""
    # The role of each end, the subject first. The last one also holds for all ends that follow.
    roles: tuple[str, ...] = ()
    # A command that everything passes through, written like a pipe: "| sort".
    filter: str = ""
    # The folder in whose library it is kept.
    folder: Path | None = field(default=None, compare=False)

    # Say by what it is found.
    @property
    def key(self) -> str:
        return word_key(self.word)

    # Name the role of the end at this place, or give nothing.
    def role(self, place: int) -> str:
        return self.roles[min(place, len(self.roles) - 1)] if self.roles else ""


@dataclass(frozen=True)
class Statement:
    # One relation as a sentence that is understood outside its own folder.
    relation_id: str
    label: str
    folder: Path
    ends: tuple[Address, ...]
    names: tuple[str, ...]
    # Say whether it joins things of several folders and is only kept in this one.
    across: bool = False

    # Say the relation in words, and where it was written when that is elsewhere.
    def sentence(self, seen_from: Path | None = None) -> str:
        words = f"{self.names[0]} — {self.label} → {', '.join(self.names[1:])}"
        # Where a relation between folders is kept says nothing about it.
        return words if self.across or seen_from in (None, self.folder) else f"{words}  (from {self.folder.name or self.folder})"
