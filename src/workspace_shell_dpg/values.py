# Values that groups carry for what is inside them. No window code here.

from __future__ import annotations

import re
from dataclasses import replace

from workspace_shell_dpg.scene import Scene, SceneCard, portal_target_path

_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_USE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")

# Names that decide which program runs or what it loads. A canvas can come from somebody else, so it may not set them.
_RESERVED = {
    "PATH", "HOME", "SHELL", "ENV", "IFS", "CDPATH", "PS4", "PROMPT_COMMAND", "SHELLOPTS", "BASHOPTS", "BASH_ENV",
    "GCONV_PATH", "NODE_OPTIONS", "NODE_PATH", "PERL5LIB", "PERL5OPT", "RUBYLIB", "RUBYOPT",
}
_RESERVED_BEGINNINGS = ("LD_", "PYTHON", "BASH_FUNC", "GIT_")


class NotValues(ValueError):
    # Says in plain words why a text cannot be used as values.
    pass


# Say why a name cannot be used, or None when it can.
def name_problem(name: str) -> str | None:
    if not _NAME.fullmatch(name):
        return f"“{name}” is not a usable name. Use letters, numbers and _, without spaces."
    if name in _RESERVED or name.startswith(_RESERVED_BEGINNINGS):
        return f"“{name}” is reserved, because it could change which programs run"
    return None


# Read lines of name = value.
def read_values(text: str) -> dict[str, str]:
    found = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        name, sign, value = line.partition("=")
        if not sign:
            raise NotValues(f"“{line.strip()}” has no = in it. Write name = value.")
        problem = name_problem(name.strip())
        if problem is not None:
            raise NotValues(problem)
        found[name.strip()] = value.strip()
    return found


# Write values the way they are typed.
def write_values(values: dict[str, str] | None) -> str:
    return "\n".join(f"{name} = {value}" for name, value in (values or {}).items())


# Collect the values that hold for a card. The innermost group that knows a name decides.
def values_around(scene: Scene, placement_id: str, around: dict[str, SceneCard] | None = None) -> dict[str, str]:
    around = scene.groups_around() if around is None else around
    found: dict[str, str] = {}
    group = around.get(placement_id)
    # The limit stops a damaged save in which groups hold each other.
    for _step in range(100):
        if group is None:
            break
        for name, value in (group.values or {}).items():
            if name_problem(name) is None:
                found.setdefault(name, value)
        group = around.get(group.placement_id)
    return found


# Put values in place of ${name}. A name nobody knows stays as it is.
def fill(text: str, values: dict[str, str]) -> str:
    return _USE.sub(lambda match: values.get(match[1], match[0]), text)


# Give a card as it reads at its place. The card itself keeps the words that were typed.
def filled(scene: Scene, card: SceneCard, around: dict[str, SceneCard] | None = None) -> SceneCard:
    path = portal_target_path(card) if card.kind == "portal" else None
    # Commands get their values when they run. The real name of a file is no place for values.
    note = card.kind != "command" and "${" in card.note_text
    label = "${" in card.label and card.label != card.source_path and card.ends is None
    if not (note or label or "${" in (path or "")):
        return card
    values = values_around(scene, card.placement_id, around)
    # The name of a group knows the values that the group carries itself.
    if card.values:
        values |= {name: value for name, value in card.values.items() if name_problem(name) is None}
    changes = {"note_text": fill(card.note_text, values)} if note else {}
    if label:
        changes["label"] = fill(card.label, values)
    if path is not None:
        changes["portal"] = {**card.portal, "target": {**card.portal["target"], "path": fill(path, values)}}
    return replace(card, **changes)
