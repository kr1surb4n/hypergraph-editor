# Helps with the beginning of lines in code. Knows only words, no window and no cursor.

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

# Files that need tabs, and files in which two spaces are usual.
_TABS = ("makefile", ".mk", ".go")
_TWO = (".yaml", ".yml", ".json", ".html", ".htm", ".xml", ".svg", ".css", ".scss", ".js", ".jsx", ".ts", ".tsx", ".vue", ".rb", ".lua", ".nix")
# Languages in which a colon opens something.
_COLONS = (".py", ".pyw", ".pyi", ".yaml", ".yml", ".nim", ".gd")

# So many lines are looked at to find the step.
_LOOKED_AT = 3000

OPENING, CLOSING = "([{", ")]}"


# Give the space at the beginning of a line.
def indent_of(line: str) -> str:
    return line[: len(line) - len(line.lstrip(" \t"))]


# Find out how a file is indented: with tabs, or with so many spaces.
def unit_of(name: str, lines: list[str]) -> str:
    votes: Counter[str] = Counter()
    before = 0
    for line in lines[:_LOOKED_AT]:
        if not line.strip():
            continue
        space = indent_of(line)
        if space.startswith("\t"):
            votes["\t"] += 1
            continue
        # One space is no step; comments like those of JavaScript are moved by one.
        if 2 <= len(space) - before <= 8:
            votes[" " * (len(space) - before)] += 1
        before = len(space)
    if votes:
        return votes.most_common(1)[0][0]
    name = name.lower()
    if name.endswith(_TABS):
        return "\t"
    return "  " if name.endswith(_TWO) else "    "


# Give the space at the beginning of a new line, from what stands before the cursor.
def after_enter(before: str, unit: str, name: str) -> str:
    words = before.strip()
    opens = words.endswith(tuple(OPENING)) or (words.endswith(":") and Path(name.lower()).suffix in _COLONS and not words.startswith("#"))
    return indent_of(before) + (unit if opens else "")


# Give the space from the cursor to the next step.
def to_next_step(before: str, unit: str) -> str:
    return unit if unit == "\t" else " " * (len(unit) - len(before.expandtabs(4)) % len(unit))


# Take one step away from the space at the beginning of a line.
def one_step_less(space: str, unit: str) -> str:
    if space.endswith("\t") or not space:
        return space[:-1]
    size = 4 if unit == "\t" else len(unit)
    # A crooked line goes to the last whole step.
    much = len(space.expandtabs(4)) % size or size
    return re.sub(f" {{1,{much}}}$", "", space)


# Move a line one step in (1) or out (-1). Empty lines stay empty.
def moved(line: str, unit: str, by: int) -> str:
    if not line.strip():
        return line
    space = indent_of(line)
    return unit + line if by > 0 else one_step_less(space, unit) + line[len(space) :]
