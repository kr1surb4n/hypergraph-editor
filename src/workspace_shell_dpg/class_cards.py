# Class diagrams on the canvas: which cards there are, how they follow the code, and which arrows the code asks for.

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from hypergraph_library import Kind
from hypergraph_library.program_classes import ProjectClasses, program_language
from hypergraph_library.python_classes import ClassInfo
from workspace_shell_dpg.graph import arrange
from workspace_shell_dpg.names import relation_size
from workspace_shell_dpg.scene import Scene, SceneCard
from workspace_shell_dpg.text_layout import line_pitch, text_width

# The kind and the look of a card for a class. A card keeps under CLASS which one it shows; a group keeps under DIAGRAM
# where its classes come from and which of them it has shown already.
CLASS, DIAGRAM = "class", "classes"
# An arrow that the code asks for says so under this name.
OF_CODE = "of_code"

# More classes than this make no picture that anybody can read.
MOST_CLASSES = 150

# How arrows look: to a class that is extended, to one that an attribute has as its type, and to code from what belongs to it.
LOOKS = {"extends": Kind("extends", head="hollow"), "has": Kind("has", head="open")} | {word: Kind(word, line="dashed", head="open") for word in ("uses", "tests", "sets up", "describes")}

SIZE = 13.0
TITLE = 17.0
ROOM = 8.0
LEAST_W, LEAST_H, MOST_W = 200.0, 64.0, 460.0
GONE = "not in the code any more"


# ---- what stands on a card ----


# List the lines of a class card with their styles. An empty line stands for a stroke.
def class_lines(info: ClassInfo) -> list[tuple[str, str]]:
    lines = [(f"«{info.about}»", "about")] if info.about else []
    lines.append((info.name, "title"))
    lines += [(f"extends {', '.join(info.outside)}", "about")] if info.outside else []
    for members in (info.fields, info.methods):
        if members:
            lines.append(("", "line"))
            lines += [(one.text, "member") for one in members]
    return lines


# Say how high a line is.
def line_height(style: str) -> float:
    return {"line": ROOM, "title": line_pitch(TITLE)}.get(style, line_pitch(SIZE))


# Say how big a card has to be for a class. Very long lines are cut.
def class_size(info: ClassInfo) -> tuple[float, float]:
    lines = class_lines(info)
    wide = max(text_width(words, TITLE if style == "title" else SIZE, "plain" if style != "member" else "mono") for words, style in lines)
    return float(round(max(LEAST_W, min(MOST_W, wide + 2 * ROOM + 2.0)))), float(round(max(LEAST_H, sum(line_height(style) for _words, style in lines) + 2 * ROOM)))


# Say which member stands at a height on a card, counted from its top.
def member_at(info: ClassInfo, inside: float) -> str | None:
    members = iter([*info.fields, *info.methods])
    y = ROOM
    for _words, style in class_lines(info):
        member = next(members) if style == "member" else None
        if y <= inside < y + line_height(style):
            return member.name if member is not None else None
        y += line_height(style)
    return None


# Say which class a card shows, as the library calls it.
def class_id(card: Any) -> str | None:
    kept = getattr(card, "extra", {}).get(CLASS)
    return f"{kept.get('file')}:{kept.get('name')}" if isinstance(kept, dict) else None


# Find the class that a card shows, or None when it is gone.
def info_of(card: SceneCard, classes: ProjectClasses) -> ClassInfo | None:
    wanted = class_id(card)
    if wanted is None:
        return None
    return next((one for one in classes.of(wanted.rpartition(":")[0]) if one.id == wanted), None)


# ---- making and following ----


# Make a card for a class.
def _card(info: ClassInfo, x: float = 0.0, y: float = 0.0) -> SceneCard:
    w, h = class_size(info)
    return SceneCard(f"class:{uuid.uuid4().hex}", x, y, w, h, label=info.name, kind=CLASS, representation_id=CLASS, extra={CLASS: _kept(info)})


# Say what a card keeps of its class: which one it is, how big the card was made, and its members, to know it under another name.
def _kept(info: ClassInfo) -> dict[str, Any]:
    return {"file": info.file, "name": info.name, "size": list(class_size(info)), "members": [one.name for one in (*info.fields, *info.methods)][:40]}


# Make a group with one card for each class, arranged so that the arrows can be followed.
def diagram_of(source: str, label: str, found: list[ClassInfo], x: float, y: float) -> list[SceneCard]:
    cards = {info.id: _card(info) for info in found}
    ends, sizes = {}, {card.placement_id: (card.w, card.h) for card in cards.values()}
    for number, (_look, word, one, other) in enumerate(_wanted(found, cards)):
        ends[f"arrow {number}"], sizes[f"arrow {number}"] = (one, other), relation_size(word)
    for name, (left, top) in arrange(ends, sizes).items():
        card = next((card for card in cards.values() if card.placement_id == name), None)
        if card is not None:
            card.x, card.y = x + left, y + top
    extra = {DIAGRAM: {"source": source, "known": [info.id for info in found]}}
    members = tuple(card.placement_id for card in cards.values())
    return [*cards.values(), SceneCard(f"classes:{uuid.uuid4().hex}", x, y, LEAST_W, 80.0, label=label, kind="group", representation_id="group", members=members, extra=extra)]


# Give what a group keeps about its classes, or None for an ordinary group.
def diagram_in(card: Any) -> dict[str, Any] | None:
    kept = getattr(card, "extra", {}).get(DIAGRAM)
    return kept if isinstance(kept, dict) and getattr(card, "members", None) is not None and isinstance(kept.get("known"), list) else None


# Say how much two classes have in common, from 0 to 1. Two empty ones have nothing in common.
def _alike(members: list[str], info: ClassInfo) -> float:
    now = {one.name for one in (*info.fields, *info.methods)}
    return len(now & set(members)) / max(len(now | set(members)), 1)


# Find classes that were renamed or moved: cards without their class, and classes that no card has shown yet.
def _renamed(lost: list[SceneCard], new: list[ClassInfo]) -> dict[str, ClassInfo]:
    pairs = []
    for card in lost:
        kept = card.extra[CLASS]
        for info in new:
            alike, same_file, same_name = _alike(kept.get("members") or [], info), info.file == kept["file"], info.name == kept["name"]
            # The only one that went and the only one that came in a file are the same, when nothing speaks against it.
            only = same_file and sum(other.extra[CLASS]["file"] == info.file for other in lost) == 1 == sum(other.file == info.file for other in new)
            if alike >= 0.6 or same_name or (only and not kept.get("members") and not info.fields and not info.methods):
                pairs.append((same_name, alike, same_file, card, info))
    found, taken = {}, set()
    for *_points, card, info in sorted(pairs, key=lambda pair: pair[:3], reverse=True):
        if card.placement_id not in found and info.id not in taken:
            found[card.placement_id] = info
            taken.add(info.id)
    return found


# Bring all diagrams of a canvas up to date with the code. Say whether any card changed.
def follow_code(scene: Scene, classes: ProjectClasses) -> bool:
    changed, index = False, scene.index()
    # Cards that were taken out of their diagram follow their class too.
    owner = {name: card for card in scene.cards if diagram_in(card) is not None for name in card.members}
    diagrams = [card for card in scene.cards if diagram_in(card) is not None]
    now = {diagram.placement_id: classes.of(str(diagram_in(diagram).get("source"))) for diagram in diagrams}
    renames: dict[str, ClassInfo] = {}
    for diagram in diagrams:
        known = set(diagram_in(diagram)["known"])
        mine = [index[name] for name in diagram.members if name in index and class_id(index[name]) is not None]
        there = {info.id for info in now[diagram.placement_id]}
        lost = [card for card in mine if class_id(card) not in there and info_of(card, classes) is None]
        renames |= _renamed(lost, [info for info in now[diagram.placement_id] if info.id not in known])
    for card in scene.cards:
        if class_id(card) is None:
            continue
        info = renames.get(card.placement_id) or info_of(card, classes)
        if info is None:
            continue
        kept, fresh = card.extra[CLASS], _kept(info)
        if kept == fresh:
            continue
        # A size that nobody changed by hand follows what stands on the card.
        if [card.w, card.h] == kept.get("size"):
            card.w, card.h = fresh["size"]
        if card.label == kept.get("name"):
            card.label = info.name
        old = class_id(card)
        # New dictionaries, because remembered steps still hold the old ones.
        card.extra = {**card.extra, CLASS: fresh}
        group = owner.get(card.placement_id)
        if group is not None and class_id(card) not in diagram_in(group)["known"]:
            # The old name is free again, so that the class can get it back.
            known = [one for one in diagram_in(group)["known"] if one != old]
            group.extra = {**group.extra, DIAGRAM: {**diagram_in(group), "known": [*known, class_id(card)]}}
        changed = True
    for diagram in diagrams:
        kept = diagram_in(diagram)
        fresh = [info for info in now[diagram.placement_id] if info.id not in set(kept["known"])][: max(0, MOST_CLASSES - len(diagram.members))]
        for info in fresh:
            card = _card(info)
            boxes = [scene.bounds(name) for name in diagram.members if scene.find_card(name) is not None]
            # New ones stand below the others, side by side where there is room.
            left, top = (min(box[0] for box in boxes), max(box[1] + box[3] for box in boxes) + 40.0) if boxes else (diagram.x, diagram.y)
            card.x, card.y = scene.free_spot(left, top, card.w, card.h)
            scene.cards.append(card)
            diagram.members = (*diagram.members, card.placement_id)
            changed = True
        if fresh:
            diagram.extra = {**diagram.extra, DIAGRAM: {**kept, "known": [*kept["known"], *(info.id for info in fresh)]}}
    return changed


# ---- arrows ----


# List the arrows between classes that have a card, as (look, word, from, to).
def _wanted(found: list[ClassInfo], cards: dict[str, SceneCard]) -> list[tuple[str, str, str, str]]:
    arrows = []
    for info in found:
        mine = cards[info.id].placement_id
        arrows += [("extends", "extends", mine, cards[base].placement_id) for base in info.extends if base in cards and base != info.id]
        # Several attributes with the same type share one arrow.
        words: dict[str, list[str]] = {}
        for name, target in info.holds:
            if target in cards and target != info.id:
                words.setdefault(target, []).append(name)
        arrows += [("has", ", ".join(names), mine, cards[target].placement_id) for target, names in words.items()]
        arrows += [("uses", "uses", mine, cards[target].placement_id) for target in info.uses if target in cards]
    return arrows


# Make the arrows that the code asks for. They are never saved, because the code decides.
def code_relations(scene: Scene, classes: ProjectClasses) -> list[SceneCard]:
    cards: dict[str, SceneCard] = {}
    found = []
    for card in scene.cards:
        info = info_of(card, classes)
        # When two cards show the same class, the arrows go to the first one.
        if info is not None and info.id not in cards:
            cards[info.id] = card
            found.append(info)
    files = {cards[info.id].placement_id: info.file for info in found}
    relations = []
    for look, word, one, other in _wanted(found, cards):
        relation = SceneCard(
            f"code:{look}:{one}:{other}", 0.0, 0.0, 0.0, 0.0, label=word, kind="relation", representation_id="relation",
            ephemeral=True, ends=(one, other), written_in=files[one], extra={OF_CODE: look},
        )  # fmt: skip
        relation.w, relation.h = relation_size(word)
        relations.append(relation)
    return relations


# Say whether a canvas has class cards at all, so that all others need no look at Python files.
def has_classes(scene: Scene) -> bool:
    return any(class_id(card) is not None or diagram_in(card) is not None for card in scene.cards)


# Say whether files with this name may have classes.
def may_show(path: str) -> bool:
    return path.endswith((".py", ".pyi")) or program_language(path) is not None


# Say whether the class of a card can be changed through it. That works for Python only.
def is_python(card: Any) -> bool:
    kept = getattr(card, "extra", {}).get(CLASS)
    return isinstance(kept, dict) and str(kept.get("file")).endswith((".py", ".pyi"))


# Give the source of a diagram for a card: a file with a program or a folder, as seen from the canvas.
def source_of(card: Any) -> str | None:
    path = getattr(card, "source_path", None)
    if not path or getattr(card, "proxy", None) is not None or getattr(card, "kind", None) not in ("file", "folder"):
        return None
    return Path(path).as_posix() if card.kind == "folder" or may_show(path) else None
