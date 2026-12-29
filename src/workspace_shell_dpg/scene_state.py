# Applies commands to a scene and remembers what each one changed. No window code here.

from __future__ import annotations

import copy
import math
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

from workspace_core.commands import Command, CommandResult
from hypergraph_library import Library
from hypergraph_library.model import word_key
from workspace_shell_dpg.files import FileStep, bad_name, explain, tied_here, write_log
from workspace_shell_dpg.hif import without_directions
from workspace_shell_dpg.materialize import FolderStep, NotPossible, plan, real_files
from workspace_shell_dpg.portal_projection import get_portal_projection, is_portal_projection_open, normalized_portal_projection
from workspace_shell_dpg.across import EdgeStep, changed_relation, new_relation
from workspace_shell_dpg.kinds import KindStep, is_color, kind_problem
from workspace_shell_dpg.sketches import DRAWING, LEAST_SIDE, SHAPES, kept_sketch, lined_up, restyled, sketch_from, sketch_of, text_box
from workspace_shell_dpg.persistence import card_from_dict
from workspace_shell_dpg.own_looks import KEPT_LOOK, OWN, look_from
from workspace_shell_dpg.relations import relation_size, shown_words
from workspace_shell_dpg.flow import PIPE, is_pipe_word
from workspace_shell_dpg.scene import (
    ARRIVED,
    WRITTEN,
    may_scroll,
    LEAST_LETTERS,
    LETTER_STEP,
    MOST_LETTERS,
    PLUG,
    STUB_PORTAL_TARGET,
    Scene,
    SceneCard,
    has_arrived,
    is_canvas_link,
    portal_target_path,
)
from workspace_shell_dpg.class_cards import DIAGRAM, OF_CODE, class_id, diagram_in
from workspace_shell_dpg.persistence import SIDECAR_DIR
from workspace_shell_dpg.piece_cards import PIECES, follow_files, renamed_path
from workspace_shell_dpg.saved_views import ViewStep, view_problem
from workspace_shell_dpg.sending import arrived_id, changes_in, common_way, is_fixed, put_contents, remember
from workspace_shell_dpg.two_files import FOLDED_H, FOLDED_W
from workspace_shell_dpg.sharing import make_groups_sound, merge_members
from workspace_shell_dpg.text_files import FilesStep, TextStep
from workspace_shell_dpg.values import filled, name_problem
from workspace_shell_dpg.sources import (
    FILE_ID_PREFIX,
    READ_ONLY,
    READ_ONLY_REASON,
    READ_WRITE,
    SourceEdit,
    may_edit_source,
    refresh_links,
    write_source_note,
)

# Size of the card of a new Unix link, as for every new file.
LINK_W, LINK_H = 160.0, 80.0

# Smallest world-space size a card may have.
MIN_CARD_W = 120.0
# What can be copied. Files and folders are real, so they are not.
COPIED = ("note", "command", DRAWING, "pieces", "group")
MIN_CARD_H = 80.0

# Size of an empty group that waits for lines, and how far it is from what sends them, so that the arrow has room.
PLUG_W, PLUG_H = 320.0, 160.0
PLUG_GAP = 140.0


# What makes no sense in the graph: levels, sizes, groups, and new cards that would not be seen there.
CANVAS_ONLY = {
    "resize_placement", "change_level", "group_placements", "leave_group", "join_group", "set_collapsed", "ungroup",
    "set_portal_projection", "add_note", "add_portal", "add_link", "make_file", "make_folder", "catch_lines", "show_library",
}

# What makes no sense in a list or a table.
NOT_IN_ROWS = {"move_placement", "resize_placement", "size_letters", "change_level", "set_collapsed", "set_portal_projection"}


# Commands about files that leave every file that is there as it is, or can be taken back completely.
UNTOUCHING = ("copy_file", "make_link", "make_file", "write_text")


# Why the words of some cards cannot be changed here.
ARRIVED_REASON = "These words come from a program. Choose “Make it my own” first; then the program leaves this card alone. Or draw a pipe from its group to a command that takes changes."


# Refuse a command with a reason a person can read.
def refuse(reason: str) -> CommandResult:
    return CommandResult(ok=False, reason=reason)


# Say why a word cannot join things on two canvases, or None when it can.
def _word_problem(label: str) -> str | None:
    if not label:
        return "Say in a word or two how they belong together"
    return "A pipe needs both its ends on one canvas. Use the other thing here first." if is_pipe_word(label) else None


# Read a numeric payload field as a finite float, or None when it is missing or malformed.
def _number(payload: dict, key: str) -> float | None:
    try:
        value = float(payload.get(key))
    except (TypeError, ValueError):
        return None
    # Reject NaN and infinity so a malformed size can never reach the scene.
    return value if math.isfinite(value) else None


# Read x, y, w and h together, or None when any of them is unusable.
def _geometry(payload: dict) -> tuple[float, float, float, float] | None:
    values = [_number(payload, key) for key in ("x", "y", "w", "h")]
    return None if any(value is None for value in values) else tuple(values)


# Copy one card without its selection, which is not part of the canvas.
def _frozen(card: SceneCard) -> SceneCard:
    clone = copy.copy(card)
    clone.selected = False
    return clone


# Take one step on a card back, or make it again: only the fields that the step changed go from old to new.
# Everything else stays as it is now, because another window may have changed it since.
def _with_step(now: SceneCard, old: SceneCard, new: SceneCard) -> SceneCard:
    clone = copy.copy(now)
    for item in fields(SceneCard):
        was, wanted = getattr(old, item.name), getattr(new, item.name)
        if item.name == "selected" or was == wanted:
            continue
        # Cards that others put into a group or took out stay so.
        if item.name == "members" and None not in (was, wanted, now.members):
            wanted = tuple(merge_members(was, wanted, now.members))
        setattr(clone, item.name, wanted)
    return clone


# Pour a remembered card into a live one, keeping the live selection.
def _pour(source: SceneCard, target: SceneCard) -> None:
    for item in fields(SceneCard):
        if item.name != "selected":
            setattr(target, item.name, getattr(source, item.name))


# What a step can change outside this canvas.
Edit = SourceEdit | FileStep | FolderStep | TextStep | FilesStep | EdgeStep | KindStep | ViewStep


@dataclass
class SceneChange:
    # The cards that differ, each as (before, after); None means the card did not exist.
    cards: dict[str, tuple[SceneCard | None, SceneCard | None]] = field(default_factory=dict)
    # The order of all cards before and after.
    order: tuple[tuple[str, ...], tuple[str, ...]] = ((), ())
    # What was changed outside this canvas: notes behind links, and real files.
    edits: tuple[Edit, ...] = ()


# Copy a card under the new names of files that were renamed outside.
def _under_new_names(card: SceneCard | None, names: dict[str, str]) -> SceneCard | None:
    if card is None:
        return None
    clone = copy.copy(card)
    new = names.get(card.placement_id)
    if new is not None:
        path = new.removeprefix(FILE_ID_PREFIX)
        # A name the user gave the card stays.
        if clone.label == clone.source_path:
            clone.label = path
        clone.placement_id, clone.source_path = new, path
    if clone.members is not None:
        clone.members = tuple(names.get(name, name) for name in clone.members)
    if clone.ends is not None:
        clone.ends = tuple(names.get(name, name) for name in clone.ends)
    follow_files(clone, lambda path: renamed_path(path, _file_names(names)))
    return clone


# Turn new names of cards into new names of their files.
def _file_names(names: dict[str, str]) -> dict[str, str]:
    return {old.removeprefix(FILE_ID_PREFIX): new.removeprefix(FILE_ID_PREFIX) for old, new in names.items() if old.startswith(FILE_ID_PREFIX)}


class SceneState:
    # Wrap one scene so a dispatcher can change it. The folder is needed to follow links.
    def __init__(self, scene: Scene, folder: Path | None = None):
        self.scene = scene
        # The group whose inside is shown while a command runs, or None.
        self._shown_group: str | None = None
        self.folder = folder
        self._edits: tuple[Edit, ...] = ()
        # What happened outside this canvas since the session last asked: changed relations, and files with other names.
        self.library_changed = False
        self.renamed_files: dict[str, str] = {}

    # Let a command change data on another canvas only through a link that allows it.
    def can_write_shared_data(self, command: Command) -> bool:
        payload = command.payload if isinstance(command.payload, dict) else {}
        card = self._target(payload)
        return card is None or card.proxy is None or may_edit_source(card)

    # Say why a real file may not be changed, or None when it may.
    def file_lock_reason(self, command: Command) -> str | None:
        payload = command.payload if isinstance(command.payload, dict) else {}
        card = self._target(payload)
        if command.name == "make_folder" and card is not None:
            # Files move along only when each of them was unlocked.
            locked = [one.label for one in real_files(self.scene, card.placement_id) if one.placement_id not in self.scene.unlocked]
            if not locked:
                return None
            more = f" and {len(locked) - 5} more" if len(locked) > 5 else ""
            return f"Real files in this group are locked: {', '.join(locked[:5])}{more}. Unlock each one to move it along, or take it out of the group."
        # Editing text can be taken back and needs no unlocking. Copying a file or linking to it leaves it as it is. What does not exist is refused later, with its own reason.
        if command.name in UNTOUCHING or card is None or card.placement_id in self.scene.unlocked:
            return None
        return f"“{card.label}” is locked. Right-click it and choose Unlock for changes."

    # ---- remembering and taking back ----

    # Remember every card as it is now.
    def capture(self) -> list[SceneCard]:
        self._edits = ()
        return [_frozen(card) for card in self.scene.cards]

    # Put all cards back the way they were remembered.
    def restore(self, captured: list[SceneCard]) -> None:
        self._become({card.placement_id: card for card in captured}, tuple(card.placement_id for card in captured))

    # Describe what changed since a moment, keeping only the cards that differ.
    def change_since(self, captured: list[SceneCard]) -> SceneChange:
        before = {card.placement_id: card for card in captured}
        after = {card.placement_id: _frozen(card) for card in self.scene.cards}
        differing = {
            name: (before.get(name), after.get(name))
            for name in {**before, **after}
            if before.get(name) != after.get(name)
        }
        return SceneChange(differing, (tuple(before), tuple(after)), self._edits)

    # Join two changes that follow each other into one.
    def merge_changes(self, first: SceneChange, second: SceneChange) -> SceneChange:
        cards = dict(first.cards)
        for name, (before, after) in second.cards.items():
            cards[name] = (cards[name][0] if name in cards else before, after)
        return SceneChange(cards, (first.order[0], second.order[1]), first.edits + second.edits)

    # Take a change back.
    def undo_change(self, change: SceneChange) -> CommandResult:
        return self._replay(change, 0)

    # Make a change again.
    def redo_change(self, change: SceneChange) -> CommandResult:
        return self._replay(change, 1)

    # Set the changed cards to one side of a change: 0 is before, 1 is after.
    def _replay(self, change: SceneChange, side: int) -> CommandResult:
        # Other canvases first: when an original cannot be put back, nothing here changes either.
        for edit in change.edits if side else reversed(change.edits):
            if isinstance(edit, EdgeStep | KindStep | ViewStep):
                reason = self._replay_edge(edit, side)
            elif not isinstance(edit, SourceEdit):
                reason = self._replay_file(edit, side)
            else:
                reason = write_source_note(self.folder, edit, backwards=side == 0)
            if reason is not None:
                return refuse(reason)
        wanted = {card.placement_id: card for card in self.scene.cards}
        known = set(change.order[0]) | set(change.order[1])
        parked = {card.placement_id for card in self.scene.parked}
        for name, sides in change.cards.items():
            old, new = sides[1 - side], sides[side]
            if new is None:
                wanted.pop(name, None)
            elif old is None:
                wanted[name] = new
            elif name in wanted:
                wanted[name] = _with_step(wanted[name], old, new)
            # What another window removed stays removed. A file that is only away for now keeps its steps.
            elif name in parked:
                wanted[name] = new
        # Files may have come or gone since: newcomers stay, and what left is not missed.
        order = [name for name in change.order[side] if name in wanted]
        order += [name for name in wanted if name not in known]
        before = {card.placement_id for card in self.scene.cards} - self._views()
        self._become(wanted, tuple(order))
        # Relations and groups that came after this step may still name what it takes away.
        self._leave_groups(before - wanted.keys())
        self._leave_relations(before)
        make_groups_sound(self.scene)
        # Remembered cards may hold old words of a linked note.
        if self.folder is not None:
            refresh_links(self.folder, self.scene)
        return CommandResult(ok=True)

    # Take a file change back (0) or make it again (1). Give back the reason when it was not done.
    def _replay_file(self, step: FileStep | FolderStep | TextStep | FilesStep, side: int) -> str | None:
        locked = step.locked(self.scene.unlocked) if side else []
        if locked:
            return f"“{', '.join(locked)}” is locked again. Unlock it first."
        try:
            step.do() if side else step.undo()
        except OSError as error:
            return explain(error)
        self._pass_lock_on(step, side)
        write_log(self.folder, step.words() if side else f"undone: {step.words()}")
        return None

    # Take a change of a relation between canvases, a kind or a view back (0) or make it again (1).
    def _replay_edge(self, step: EdgeStep | KindStep | ViewStep, side: int) -> str | None:
        try:
            step.do() if side else step.undo()
        except OSError as error:
            return explain(error)
        self.library_changed = True
        return None

    # An unlocked card stays unlocked under its other name.
    def _pass_lock_on(self, step: FileStep | FolderStep | TextStep | FilesStep, side: int) -> None:
        if isinstance(step, FolderStep):
            # What moved into a new folder is locked again, there and when it comes back.
            self.scene.unlocked -= {card for card, _source in step.moves}
            return
        old, new = (step.card, step.card_after) if side else (step.card_after, step.card)
        if None not in (old, new) and old != new:
            self.renamed_files[old] = new
        if step.card_after is not None and old in self.scene.unlocked:
            self.scene.unlocked.discard(old)
            self.scene.unlocked.add(new)

    # Make the scene hold exactly these cards, reusing the live card objects where possible.
    def _become(self, wanted: dict[str, SceneCard], order: tuple[str, ...]) -> None:
        live = self.scene.index()
        cards = []
        for name in order:
            source = wanted[name]
            card = live.get(name)
            if card is None:
                card = copy.copy(source)
            elif card is not source:
                _pour(source, card)
            cards.append(card)
        self.scene.cards[:] = cards

    # Take over what a fresh look at the folder found. Give back the ids that came and those that went.
    def take_over(self, fresh: Scene, renames: dict[str, str]) -> tuple[list[str], list[str]]:
        for card in self.scene.cards:
            card.placement_id = renames.get(card.placement_id, card.placement_id)
        before = [card.placement_id for card in self.scene.cards]
        found = {card.placement_id: card for card in fresh.cards}
        # Everything keeps its turn in the pile; newcomers go last.
        order = [name for name in before if name in found]
        old = set(before)
        came = [name for name in found if name not in old]
        self._become(found, (*order, *came))
        for card in self.scene.cards if renames else ():
            follow_files(card, lambda path: renamed_path(path, _file_names(renames)))
        self.scene.parked = fresh.parked
        # Old entries stay, because undo may bring back a relation that needs them.
        self.scene.far.update(fresh.far)
        self.scene.picked = [renames.get(name, name) for name in self.scene.picked]
        gone = [name for name in before if name not in found]
        # Whatever happened to a file outside, its card has to be unlocked anew.
        self.scene.unlocked -= {*gone, *renames}
        return came, gone

    # Rewrite a remembered change for files that were renamed outside.
    def renamed_change(self, change: SceneChange, names: dict[str, str]) -> SceneChange:
        cards = {
            names.get(name, name): (_under_new_names(before, names), _under_new_names(after, names))
            for name, (before, after) in change.cards.items()
        }
        order = tuple(tuple(names.get(name, name) for name in side) for side in change.order)
        edits = tuple(
            edit if isinstance(edit, SourceEdit) else edit.renamed(names)
            for edit in change.edits
        )
        return SceneChange(cards, order, edits)

    # ---- commands ----

    # Find the handler for a command and run it.
    def _apply_command(self, command: Command) -> bool | CommandResult:
        handler = self._HANDLERS.get(command.name)
        payload = command.payload if isinstance(command.payload, dict) else {}
        targets = self._targets(payload) or []
        if any(card.across is not None for card in targets):
            return self._change_across(command.name, payload, targets)
        # A relation from a folder above has one home, and only there can it be changed.
        for card in targets:
            if OF_CODE in card.extra:
                if card.placement_id.startswith("code:joined:"):
                    return refuse(f"What “{Path(card.written_in).name}” says makes this arrow. Remove the card at its other end, or change its words.")
                stop = "Right-click it and choose Stop extending." if card.extra[OF_CODE] == "extends" else "Change the attribute, and it changes too."
                return refuse(f"The code in “{Path(card.written_in).name}” says this. {stop}")
            if card.written_in is not None:
                return refuse(f"This relation was written in “{Path(card.written_in).name}”. Go there to change it.")
        if handler is None:
            return False
        if self.scene.perspective == "graph":
            if command.name in CANVAS_ONLY:
                return refuse("This belongs to the canvas. Press C to go there.")
            if command.name == "move_placement":
                return self._move_in_graph(payload)
        elif self.scene.perspective != "canvas" and command.name in NOT_IN_ROWS:
            return refuse("This belongs to the canvas. Press C to go there.")
        # All other places and sizes in here are those of the canvas, whatever is shown.
        focus, before = self.scene.focus, {card.placement_id for card in self.scene.cards}
        # Commands work on the whole canvas, but grouping wants to know whether a group's inside is shown.
        self._shown_group = focus
        with self.scene.seen_as("canvas"):
            result = handler(self, payload)
            done = result.ok if isinstance(result, CommandResult) else result
            if done and focus is not None:
                self._bring_into(focus, before)
        return result

    # What was made in the window of a group belongs to that group, or it would not be seen there.
    def _bring_into(self, group_id: str, before: set[str]) -> None:
        group, around = self.scene.find_card(group_id), self.scene.groups_around()
        new = [
            card.placement_id
            for card in self.scene.cards
            if card.ends is None and card.placement_id not in before and card.placement_id not in around
            # A new frame around the shown group must not go into it.
            and group_id not in self.scene.with_members([card.placement_id])
        ]
        if group is not None and group.members is not None and new:
            group.members = (*group.members, *new)

    # Move cards in the graph. Their places on the canvas stay.
    def _move_in_graph(self, payload: dict) -> bool:
        cards, dx, dy = self._targets(payload), _number(payload, "dx"), _number(payload, "dy")
        if cards is None or dx is None or dy is None:
            return False
        before = {card.placement_id: self.scene.bounds(card.placement_id) for card in cards}
        # Things first: words go along with them, so what is left for a word is known only afterwards.
        for card in sorted(cards, key=lambda card: self.scene.depth(card.placement_id)):
            x, y, _w, _h = before[card.placement_id]
            if card.ends is None:
                card.graph = (x + dx, y + dy)
                continue
            now_x, now_y, _w, _h = self.scene.bounds(card.placement_id)
            moved_x, moved_y = card.graph or (0.0, 0.0)
            card.graph = (moved_x + x + dx - now_x, moved_y + y + dy - now_y)
        return True

    # Forget where things were dragged to in the graph, so that it arranges itself again.
    def _tidy_graph(self, _payload: dict) -> bool | CommandResult:
        moved = [card for card in self.scene.cards if card.graph is not None]
        if not moved:
            return refuse("The graph is tidy already")
        for card in moved:
            card.graph = None
        return True

    # Find the card a payload talks about, optionally only of one kind.
    def _target(self, payload: dict, kind: str | None = None) -> SceneCard | None:
        card = self.scene.find_card(payload.get("placement_id"))
        return card if card is not None and (kind is None or card.kind == kind) else None

    # Find all cards a payload names, or None when one of them is unknown.
    def _targets(self, payload: dict) -> list[SceneCard] | None:
        index = self.scene.index()
        names = payload.get("placement_ids") or [payload.get("placement_id")]
        return [index[name] for name in names] if all(name in index for name in names) else None

    # Say whether a new card may use this id.
    def _is_free(self, placement_id: Any) -> bool:
        return bool(placement_id) and self.scene.find_card(placement_id) is None

    # Move cards, taking along whatever is inside the groups among them.
    def _move(self, payload: dict) -> bool:
        cards, dx, dy = self._targets(payload), _number(payload, "dx"), _number(payload, "dy")
        if cards is None or dx is None or dy is None:
            return False
        index = self.scene.index()
        # Where the word of a relation is depends on its cards, so note it before they move.
        words = {card.placement_id: self.scene.bounds(card.placement_id) for card in cards if card.ends is not None}
        for name in self.scene.with_members([card.placement_id for card in cards]):
            if name not in words:
                index[name].x += dx
                index[name].y += dy
        # Then put the word exactly where it was dragged to, first those that others are built on.
        for name in sorted(words, key=self.scene.depth):
            x, y, _w, _h = words[name]
            now_x, now_y, _w, _h = self.scene.bounds(name)
            index[name].x += x + dx - now_x
            index[name].y += y + dy - now_y
        return True

    # Resize a card, never below the smallest size.
    def _resize(self, payload: dict) -> bool | CommandResult:
        card, w, h = self._target(payload), _number(payload, "w"), _number(payload, "h")
        if card is None or w is None or h is None:
            return False
        if card.ends is not None:
            return refuse("The word of a relation has its own size")
        # A drawing may be a thin line.
        least = (LEAST_SIDE, LEAST_SIDE) if card.kind == DRAWING else (MIN_CARD_W, MIN_CARD_H)
        card.w, card.h = max(w, least[0]), max(h, least[1])
        return True

    # Put something drawn on the canvas.
    def _add_drawing(self, payload: dict) -> bool:
        geometry, sketch = _geometry(payload), sketch_from(payload.get("drawing") or {})
        if geometry is None or sketch is None or not self._is_free(payload.get("placement_id")):
            return False
        x, y, w, h = geometry
        text, color = str(payload.get("text") or ""), payload.get("color")
        if sketch.shape == "text":
            if not text.strip():
                return False
            w, h = text_box(text)
        extra = {DRAWING: kept_sketch(sketch), **({"color": color} if is_color(color) else {})}
        self.scene.cards.append(
            SceneCard(str(payload["placement_id"]), x, y, max(w, LEAST_SIDE), max(h, LEAST_SIDE), label=SHAPES[sketch.shape], kind=DRAWING, representation_id=DRAWING, note_text=text, extra=extra)
        )
        return True

    # Change how drawings look, or what is written in them. Other cards stay as they are.
    def _set_drawing(self, payload: dict) -> bool:
        cards, style = [card for card in self._targets(payload) or () if sketch_of(card) is not None], payload.get("style") or {}
        for card in cards:
            sketch = restyled(sketch_of(card), style)
            card.extra = {**card.extra, DRAWING: kept_sketch(sketch)}
            if is_color(style.get("color")):
                card.extra["color"] = style["color"]
            if isinstance(style.get("text"), str):
                card.note_text = style["text"]
                if sketch.shape == "text":
                    card.w, card.h = text_box(card.note_text, card.letters)
        return bool(cards)

    # Put cards in line with each other, or at the same distance. Groups move with all that is in them.
    def _align(self, payload: dict) -> bool | CommandResult:
        cards = [card for card in self._targets(payload) or () if card.ends is None]
        inside = {name for card in cards if card.members is not None for name in self.scene.with_members(card.members)}
        boxes = {card.placement_id: self.scene.bounds(card.placement_id) for card in cards if card.placement_id not in inside}
        moves = lined_up(boxes, str(payload.get("way")))
        if len(boxes) < 2 or not moves:
            return refuse("Choose at least two cards to line them up (Ctrl+click adds a card)")
        for name, (dx, dy) in moves.items():
            if dx or dy:
                self._move({"placement_id": name, "dx": dx, "dy": dy})
        return True

    # Put copies of cards on the canvas, with the arrows between them.
    def _paste(self, payload: dict) -> bool:
        dx, dy = _number(payload, "dx") or 0.0, _number(payload, "dy") or 0.0
        new: list[SceneCard] = []
        for record in payload.get("cards") or ():
            try:
                card = card_from_dict(record)
            except (TypeError, ValueError, AttributeError):
                continue
            if card is None or not self._is_free(card.placement_id) or any(one.placement_id == card.placement_id for one in new):
                continue
            ends = record.get("ends")
            if card.kind == "relation" and isinstance(ends, list) and card.label.strip():
                card.ends = tuple(str(name) for name in ends)
                card.w, card.h = relation_size(shown_words(card.label))
            elif card.kind not in COPIED or not (0 < card.w < 1e6 and 0 < card.h < 1e6):
                continue
            else:
                card.x, card.y = card.x + dx, card.y + dy
            # What only the disk or another canvas knows does not belong to a copy.
            card.source_path = card.file_id = card.origin = card.graph = None
            new.append(card)
        names = {card.placement_id for card in new if card.ends is None}
        for card in new:
            if card.members is not None or card.kind == "group":
                card.members = tuple(name for name in dict.fromkeys(card.members or ()) if name in names and name != card.placement_id)
        kept = [card for card in new if (card.ends is None or (len(set(card.ends)) > 1 and set(card.ends) <= names)) and card.members != ()]
        self.scene.cards += kept
        return bool(kept)

    # Put a new note on the canvas.
    def _add_note(self, payload: dict) -> bool | CommandResult:
        geometry = _geometry(payload)
        # Check everything before adding so a bad payload never half-creates a card.
        if geometry is None or not self._is_free(payload.get("placement_id")):
            return False
        if payload.get("kind") == "command" and not str(payload.get("note_text") or "").strip():
            return refuse("Type a command first")
        x, y, w, h = geometry
        source_path, note_text, every = payload.get("source_path"), payload.get("note_text"), _number(payload, "every")
        self.scene.cards.append(
            SceneCard(
                placement_id=str(payload["placement_id"]),
                x=x,
                y=y,
                w=max(w, MIN_CARD_W),
                h=max(h, MIN_CARD_H),
                label=str(payload.get("label") or ""),
                kind=str(payload.get("kind") or "note"),
                representation_id=str(payload.get("representation_id") or "virtual_note"),
                # Notes are kept by default; only an explicit flag makes one throwaway.
                ephemeral=bool(payload.get("ephemeral", False)),
                note_text="" if note_text is None else str(note_text),
                source_path=None if source_path is None else str(source_path),
                origin=payload.get("origin"),
                every=every if every is not None and every >= 1 else None,
                extra={PIECES: payload[PIECES]} if isinstance(payload.get(PIECES), list) else {},
            )
        )
        return True

    # Put a new portal on the canvas.
    def _add_portal(self, payload: dict) -> bool:
        geometry = _geometry(payload)
        if geometry is None or not self._is_free(payload.get("placement_id")):
            return False
        x, y, w, h = geometry
        portal = payload.get("portal")
        # Fall back to safe portal metadata when the payload brings none.
        if not isinstance(portal, dict):
            portal = {
                "target": dict(STUB_PORTAL_TARGET),
                "mode": "open_in_place",
                "mutability": "read_only_linked",
                "view_state": {},
                "extensions": {},
            }
        self.scene.cards.append(
            SceneCard(
                placement_id=str(payload["placement_id"]),
                x=x,
                y=y,
                w=max(w, MIN_CARD_W),
                h=max(h, MIN_CARD_H),
                label=str(payload.get("label") or "Portal"),
                kind="portal",
                representation_id=str(payload.get("representation_id") or "portal_frame"),
                portal=portal,
            )
        )
        return True

    # Change the words of a note.
    def _set_note_text(self, payload: dict) -> bool | CommandResult:
        card = self._target(payload)
        if card is None or "note_text" not in payload:
            return False
        note_text = "" if payload.get("note_text") is None else str(payload["note_text"])
        if card.proxy is not None:
            return self._edit_original(card, note_text)
        if is_fixed(self.scene, card):
            return refuse(ARRIVED_REASON)
        card.note_text = note_text
        return True

    # Change a note on another canvas through its link.
    def _edit_original(self, card: SceneCard, note_text: str) -> bool | CommandResult:
        if card.kind != "note" or self.folder is None:
            return refuse("Files cannot be edited here yet")
        if not may_edit_source(card):
            return refuse(READ_ONLY_REASON)
        edit = SourceEdit(card.proxy, card.note_text, note_text)
        reason = write_source_note(self.folder, edit)
        if reason is not None:
            return refuse(reason)
        self._edits = (edit,)
        # Other links to the same note show the new words too.
        refresh_links(self.folder, self.scene)
        return True

    # Put a link to something on another canvas here.
    def _add_link(self, payload: dict) -> bool:
        geometry, target = _geometry(payload), payload.get("target")
        if geometry is None or not isinstance(target, dict) or not self._is_free(payload.get("placement_id")):
            return False
        x, y, w, h = geometry
        self.scene.cards.append(
            SceneCard(
                placement_id=str(payload["placement_id"]),
                x=x,
                y=y,
                w=max(w, MIN_CARD_W),
                h=max(h, MIN_CARD_H),
                label=str(payload.get("label") or ""),
                kind=str(payload.get("kind") or "note"),
                representation_id=str(payload.get("representation_id") or "fallback"),
                note_text=str(payload.get("note_text") or ""),
                proxy={"canvas": str(target["canvas"]), "element": str(target["element"]), "mutability": READ_ONLY},
            )
        )
        if self.folder is not None:
            refresh_links(self.folder, self.scene)
        return True

    # Allow or forbid changing the original through a link.
    def _set_mutability(self, payload: dict) -> bool | CommandResult:
        card = self._target(payload)
        if card is None or card.proxy is None or payload.get("mutability") not in (READ_ONLY, READ_WRITE):
            return False
        if card.kind != "note" and payload["mutability"] == READ_WRITE:
            return refuse("Files cannot be edited here yet")
        # A new dictionary, because remembered steps still hold the old one.
        card.proxy = {**card.proxy, "mutability": payload["mutability"]}
        return True

    # Change how a card is shown.
    def _set_representation(self, payload: dict) -> bool:
        card = self._target(payload)
        if card is None or payload.get("representation_id") is None:
            return False
        card.representation_id = str(payload["representation_id"])
        return True

    # Give a group, a portal or another card a new name.
    def _set_label(self, payload: dict) -> bool | CommandResult:
        card = self._target(payload)
        label = str(payload.get("label") or "").strip()
        if card is None:
            return False
        if not label:
            return refuse("A name cannot be empty")
        if is_fixed(self.scene, card):
            return refuse(ARRIVED_REASON)
        card.label = label
        if card.ends is not None:
            card.w, card.h = relation_size(shown_words(label))
        return True

    # Give a group its values, all at once.
    def _set_values(self, payload: dict) -> bool | CommandResult:
        card, values = self._target(payload, "group"), payload.get("values")
        if card is None or not isinstance(values, dict):
            return False
        problem = next((problem for name in values if (problem := name_problem(str(name)))), None)
        if problem is not None:
            return refuse(problem)
        card.values = {str(name): str(value) for name, value in values.items()} or None
        return True

    # Say how often a script runs, once somebody has started it.
    def _set_every(self, payload: dict) -> bool:
        card = self._target(payload)
        if card is None or card.kind not in ("file", "command", "note"):
            return False
        every = _number(payload, "every")
        card.every = every if every is not None and every >= 1 else None
        return True

    # Give a card a look that the user made. The card keeps what the look is.
    def _set_look(self, payload: dict) -> bool | CommandResult:
        card, look = self._target(payload), look_from(payload.get("look"))
        if card is None or look is None:
            return False
        if card.kind not in ("file", "folder") or not card.source_path:
            return refuse("Only a file or a folder can have a look of your own")
        card.extra = {**card.extra, KEPT_LOOK: asdict(look)}
        card.representation_id = OWN
        return True

    # Give cards a colour of their own, or the usual one again.
    def _set_color(self, payload: dict) -> bool | CommandResult:
        cards, color = [card for card in self._targets(payload) or () if card.ends is None], payload.get("color")
        if not cards:
            return refuse("The colour of an arrow belongs to its kind: right-click it, Kind of arrow…")
        if color is not None and not is_color(color):
            return refuse("A colour is # and six signs from 0 to f, such as #68a0f0")
        for card in cards:
            card.extra = {name: value for name, value in card.extra.items() if name != "color"} | ({"color": color} if color else {})
        return True

    # Let what some cards show scroll, or not.
    def _set_scrolling(self, payload: dict) -> bool | CommandResult:
        cards = [card for card in self._targets(payload) or () if may_scroll(card)]
        if not cards:
            return refuse("Only a card that shows words can scroll")
        for card in cards:
            # A new dictionary, because remembered steps still hold the old one.
            card.extra = {name: value for name, value in card.extra.items() if name != "scrolls"} | ({"scrolls": True} if payload.get("on") else {})
        return True

    # Show another page, sheet or table of a file.
    def _set_part(self, payload: dict) -> bool:
        card, part = self._target(payload), payload.get("part")
        if card is None or card.kind != "file" or not isinstance(part, int) or part < 1:
            return False
        # A new dictionary, because remembered steps still hold the old one.
        card.extra = {**card.extra, "part": part}
        return True

    # Make letters a number of steps bigger or smaller; no steps means the normal size.
    def _size_letters(self, payload: dict) -> bool | CommandResult:
        cards, by = self._targets(payload), _number(payload, "by")
        if not cards or by is None:
            return False
        fitting = [card for card in cards if card.ends is None]
        if not fitting:
            return refuse("The word on an arrow has its own size")
        # Only the canvas shows what is inside a portal.
        looks_inside = self.scene.perspective == "canvas"
        opened = [card for card in fitting if looks_inside and card.portal is not None and is_portal_projection_open(card)]
        fitting = [card for card in fitting if card.portal is None or is_canvas_link(card)]
        if not fitting and not opened:
            return refuse("Open the portal on the canvas first. Then this sizes what is inside.")
        changed = False
        for card in fitting:
            before = card.letters
            card.letters = max(LEAST_LETTERS, min(MOST_LETTERS, round(before * LETTER_STEP**by, 6))) if by else 1.0
            # Steps there and back end exactly where they began.
            if abs(card.letters - 1.0) < 0.001:
                card.letters = 1.0
            changed = changed or card.letters != before
            sketch = sketch_of(card)
            if sketch is not None and sketch.shape == "text":
                # A text of its own is as big as its letters.
                card.w, card.h = card.w * card.letters / before, card.h * card.letters / before
        for card in opened:
            changed = self._zoom_inside(card, by) or changed
        if not changed:
            return refuse("The letters have their normal size already" if not by else f"The letters are as {'big' if by > 0 else 'small'} as they can be")
        return True

    # Show the inside of an open portal bigger or smaller, with its corner staying where it is.
    def _zoom_inside(self, card: SceneCard, by: float) -> bool:
        inside = get_portal_projection(card)
        zoom = max(0.2, min(5.0, inside["zoom"] * LETTER_STEP**by)) if by else 1.0
        grown = zoom / inside["zoom"]
        if abs(grown - 1.0) < 0.001:
            return False
        moved = {"pan_x": inside["pan_x"] * grown, "pan_y": inside["pan_y"] * grown, "zoom": zoom}
        return self._set_portal_projection({"placement_id": card.placement_id, **moved})

    # Join cards with a word or a short phrase.
    def _add_relation(self, payload: dict) -> bool | CommandResult:
        ends, label = payload.get("ends"), " ".join(str(payload.get("label") or "").split())
        if not isinstance(ends, (list, tuple)) or not self._is_free(payload.get("placement_id")):
            return False
        cards = [self.scene.find_card(name) for name in dict.fromkeys(ends)]
        if None in cards:
            return False
        # A relation from above has no lasting name here that could be saved.
        if any(card.written_in is not None for card in cards):
            return refuse("One of these relations was written in a folder above. Go there to relate it.")
        if len(cards) < 2:
            return refuse("Choose at least two cards to relate (Ctrl+click adds a card)")
        if not label:
            return refuse("Say in a word or two how they belong together")
        w, h = relation_size(shown_words(label))
        relation = SceneCard(
            placement_id=str(payload["placement_id"]),
            x=0.0,
            y=0.0,
            w=w,
            h=h,
            label=label,
            kind="relation",
            representation_id="relation",
            ends=tuple(card.placement_id for card in cards),
        )
        # Between cards of one program it is for that program too, when that can hear of it.
        way = common_way(self.scene, cards, label)
        if way is not None:
            name = relation.placement_id
            relation.placement_id, relation.extra = arrived_id(way, "edge", name), {ARRIVED: {"from": way, "name": name}}
        self.scene.cards.append(relation)
        relation.x, relation.y = self._room_for_word(relation)
        return True

    # Relate things that lie on different canvases.
    def _relate_across(self, payload: dict) -> CommandResult:
        label = " ".join(str(payload.get("label") or "").split())
        reason = _word_problem(label)
        if reason is not None:
            return refuse(reason)
        try:
            return self._do_edge_step(new_relation(list(payload["ends"]), label, self.folder))
        except ValueError as error:
            return refuse(str(error))

    # Change a relation between canvases in the library that keeps it.
    def _change_across(self, name: str, payload: dict, cards: list[SceneCard]) -> CommandResult:
        if name not in ("set_label", "turn_relation", "remove_placements"):
            return refuse("A relation to another canvas can only be renamed, turned around or removed")
        if len(cards) > 1:
            return refuse("Remove a relation to another canvas by itself")
        card, how = cards[0], {}
        if name == "set_label":
            how["label"] = " ".join(str(payload.get("label") or "").split())
            reason = _word_problem(how["label"])
            if reason is not None:
                return refuse(reason)
        how |= {"turn": name == "turn_relation", "remove": name == "remove_placements"}
        try:
            step = changed_relation(Path(card.written_in), card.across, self.folder, **how)
        except ValueError as error:
            return refuse(str(error))
        return refuse("This relation is not there any more") if step is None else self._do_edge_step(step)

    # Change what is kept beside the canvas, and remember the step.
    def _do_edge_step(self, step: EdgeStep | KindStep | ViewStep) -> CommandResult:
        try:
            step.do()
        except OSError as error:
            return refuse(explain(error))
        self._edits, self.library_changed = (step,), True
        return CommandResult(ok=True)

    # Say how all arrows with one word look, or take that away again.
    def _set_kind(self, payload: dict) -> CommandResult:
        kind, home = payload.get("kind"), Path(payload.get("home") or self.folder)
        key = word_key(kind.word if kind is not None else str(payload.get("word") or ""))
        reason = kind_problem(kind) if kind is not None else None
        if reason is not None:
            return refuse(reason)
        try:
            before = next((one for one in Library(home).kinds() if one.key == key), None)
        except ValueError as error:
            return refuse(str(error))
        if payload.get("new") and before is not None:
            return refuse(f"There is already a kind “{before.word}” there. Change that one instead.")
        if before is None and kind is None:
            return refuse("This kind of arrow is not there any more")
        return self._do_edge_step(KindStep(home, before, kind))

    # Keep a view under its name, in place of an older one when that is given, or take it away.
    def _set_view(self, payload: dict) -> CommandResult:
        view, old = payload.get("view"), payload.get("old")
        reason = view_problem(view) if view is not None else None if old is not None else "There is no view to take away"
        return refuse(reason) if reason is not None else self._do_edge_step(ViewStep(Path(payload.get("home") or self.folder), old, view))

    # Find how far the word of a new relation must step aside so that it covers nothing.
    def _room_for_word(self, relation: SceneCard) -> tuple[float, float]:
        x, y, w, h = self.scene.bounds(relation.placement_id)
        taken = [
            placed
            for placed in self.scene.layout()
            # An open group is only a frame, so a word may lie on it.
            if placed.card is not relation and (placed.card.members is None or placed.card.collapsed)
        ]
        # Try the middle first, then further and further below, above, right and left of it.
        steps = [(0.0, 0.0)]
        for far in range(10, 210, 10):
            steps += [(0.0, far), (0.0, -far), (far, 0.0), (-far, 0.0)]
        for dx, dy in steps:
            left, top = x + dx, y + dy
            if not any(p.x < left + w and left < p.x + p.w and p.y < top + h and top < p.y + p.h for p in taken):
                return (dx, dy)
        return (0.0, 0.0)

    # Make the next card the subject of a relation. With two cards this turns the arrow around.
    def _turn_relation(self, payload: dict) -> bool | CommandResult:
        card = self._target(payload, "relation")
        if card is None:
            return False
        if is_fixed(self.scene, card):
            return refuse(ARRIVED_REASON)
        card.ends = (*card.ends[1:], card.ends[0])
        card.extra = without_directions(card.extra)
        return True

    # Put an empty group beside a card and connect them, so that the lines of the card arrive in the group.
    def _catch_lines(self, payload: dict) -> bool:
        card = self._target(payload)
        if card is None or not self._is_free(payload.get("group_id")) or not self._is_free(payload.get("relation_id")):
            return False
        left, top, wide, _high = self.scene.bounds(card.placement_id)
        x, y = self.scene.free_spot(left + wide + PLUG_GAP, top, PLUG_W, PLUG_H)
        self.scene.cards.append(
            SceneCard(
                placement_id=str(payload["group_id"]),
                x=x,
                y=y,
                w=PLUG_W,
                h=PLUG_H,
                label="What arrives",
                kind="group",
                representation_id="group",
                members=(),
                extra={PLUG: True},
            )
        )
        ends = [card.placement_id, payload["group_id"]]
        return self._add_relation({"placement_id": payload["relation_id"], "ends": ends, "label": PIPE}) is True

    # Give up what the user changed on the cards of a program and what the program did not take over.
    def _forget_changes(self, payload: dict) -> bool | CommandResult:
        group = self._target(payload, "group")
        if group is None:
            return False
        changes = changes_in(group)
        if not changes:
            return refuse("Nothing waits here")
        known = self.scene.index()
        self._take_off({name for name, said in changes.items() if said is None})
        for name, said in changes.items():
            if said is not None and name in known:
                put_contents(known[name], said)
        remember(group, {})
        return True

    # Put a picture of the library of a folder here: a command that says it, a group for the cards, and one that takes changes.
    def _show_library(self, payload: dict) -> bool | CommandResult:
        # Small commands leave room for what matters.
        watch_w, watch_h = 200.0, 100.0
        x, y = self.scene.free_spot(payload["x"], payload["y"], watch_w + PLUG_GAP + PLUG_W, 2 * watch_h + 40.0)
        watch, group, change = (payload[key] for key in ("watch", "group", "change"))
        self._add_note({**watch, "x": x, "y": y, "w": watch_w, "h": watch_h})
        self._add_note({**change, "x": x, "y": y + watch_h + 40.0, "w": watch_w, "h": watch_h})
        if not self._catch_lines({"placement_id": watch["placement_id"], **group}):
            return False
        self.scene.card_by_id(group["group_id"]).label = payload["label"]
        return self._add_relation({"placement_id": payload["back"], "ends": [group["group_id"], change["placement_id"]], "label": PIPE})

    # Take cards over from the program that made them. For a group this means all that is in it.
    def _make_own(self, payload: dict) -> bool | CommandResult:
        if self._targets(payload) is None:
            return False
        names = set(self.scene.with_members(payload["placement_ids"]))
        plugs = {name for name in names if self.scene.card_by_id(name).members is not None}
        # Relations are in no group, but they came through one.
        meant = [
            card for card in self.scene.cards
            if has_arrived(card) and (card.placement_id in names or (card.ends is not None and card.extra[ARRIVED].get("from") in plugs))
        ]
        if not meant:
            return refuse("Nothing here came from a program")
        for card in meant:
            # A new dictionary, because remembered steps still hold the old one.
            card.extra = {key: value for key, value in card.extra.items() if key != ARRIVED}
        return True

    # Put cards that were read from a file on the canvas, all in one step.
    def _add_things(self, payload: dict) -> bool:
        cards, more, index = payload.get("cards") or (), payload.get("more") or {}, self.scene.index()
        names = {card.placement_id for card in cards}
        if not (cards or more) or len(names) != len(cards) or names & index.keys() or more.keys() - index.keys():
            return False
        # Cards of pieces that are here already may get more of them in the same step.
        for name, records in more.items():
            index[name].extra = {**index[name].extra, PIECES: list(records)}
        self.scene.cards += [copy.copy(card) for card in cards]
        return True

    # Let a diagram show all classes again, also those that were taken away.
    def _show_classes(self, payload: dict) -> bool:
        group = self._target(payload, "group")
        if group is None or diagram_in(group) is None:
            return False
        index = self.scene.index()
        here = [class_id(index[name]) for name in group.members if name in index and class_id(index[name]) is not None]
        group.extra = {**group.extra, DIAGRAM: {**diagram_in(group), "known": here}}
        return True

    # Point a portal at a folder, or clear it when the path is empty.
    def _set_portal_target(self, payload: dict) -> bool:
        card = self._target(payload, "portal")
        if card is None or "path" not in payload:
            return False
        path = str(payload.get("path") or "").strip()
        # Work on a copy so other portal fields and remembered steps stay intact.
        portal = dict(card.portal) if isinstance(card.portal, dict) else {}
        portal["target"] = {"path": path, "kind": "folder_canvas"} if path else dict(STUB_PORTAL_TARGET)
        card.portal = portal
        return True

    # Open or close the look inside a portal, or move its inner camera.
    def _set_portal_projection(self, payload: dict) -> bool:
        card = self._target(payload, "portal")
        updates = {key: payload[key] for key in ("open", "pan_x", "pan_y", "zoom") if key in payload}
        if card is None or not updates:
            return False
        portal = dict(card.portal) if isinstance(card.portal, dict) else {}
        view_state = dict(portal["view_state"]) if isinstance(portal.get("view_state"), dict) else {}
        current = normalized_portal_projection(view_state.get("projection"), default_open=False)
        # Merge only what the command brings; the rest of the camera stays.
        view_state["projection"] = normalized_portal_projection({**current, **updates}, default_open=current["open"])
        portal["view_state"] = view_state
        card.portal = portal
        return True

    # Take canvas objects off the canvas. Files stay: they are not ours to remove.
    def _remove(self, payload: dict) -> bool | CommandResult:
        cards = self._targets(payload)
        if cards is None:
            return False
        if any(card.kind in ("file", "folder") and card.proxy is None for card in cards):
            return refuse("Files are locked. Hide the card, or right-click it to unlock its file.")
        self._take_off({card.placement_id for card in cards})
        return True

    # List the cards that are only a view of what another program wrote.
    def _views(self) -> set[str]:
        return {card.placement_id for card in self.scene.cards if card.extra.get(WRITTEN) is True}

    # Take cards off the canvas and out of everything that mentions them.
    def _take_off(self, gone: set[str]) -> None:
        remembered, views = self._levels(), self._views()
        self.scene.cards[:] = [card for card in self.scene.cards if card.placement_id not in gone]
        self._leave_groups(gone - views)
        self._leave_relations(set(remembered) - views)
        self._keep_levels(remembered)

    # Take removed cards out of the relations that joined them. A relation needs two ends to stay.
    def _leave_relations(self, before: set[str]) -> None:
        # Only what was just removed counts; an end whose file is missing may still come back.
        gone = before - {card.placement_id for card in self.scene.cards}
        # A relation that goes may be the end of another one, so look again until nothing more goes.
        while gone:
            lost, kept = set(), []
            for card in self.scene.cards:
                if card.ends is not None and gone & set(card.ends):
                    card.ends = tuple(name for name in card.ends if name not in gone)
                    if len(card.ends) < 2:
                        lost.add(card.placement_id)
                        continue
                kept.append(card)
            self.scene.cards[:] = kept
            gone = lost

    # Remember which group every card is in and how high the card lies.
    def _levels(self) -> dict[str, tuple[str | None, int]]:
        around = self.scene.groups_around()
        return {
            card.placement_id: (
                around[card.placement_id].placement_id if card.placement_id in around else None,
                self.scene.level(card.placement_id),
            )
            for card in self.scene.cards
        }

    # Cards that changed groups stay as high as they were, though the group's level no longer counts.
    def _keep_levels(self, remembered: dict[str, tuple[str | None, int]]) -> None:
        now = self._levels()
        for card in self.scene.cards:
            name = card.placement_id
            if name in remembered and now[name][0] != remembered[name][0]:
                card.z += remembered[name][1] - self.scene.level(name)

    # Move cards up or down by whole levels, or just above or below everything else.
    def _change_level(self, payload: dict) -> bool | CommandResult:
        cards, by, edge = self._targets(payload), _number(payload, "by"), payload.get("edge")
        if not cards:
            return False
        # A relation always lies with its cards, so it has no level to change.
        cards = [card for card in cards if card.ends is None]
        if not cards:
            return refuse("A relation lies with the cards it joins. Move those up or down.")
        # A card inside another chosen group rises with that group, not twice.
        inside = {name for card in cards for name in self.scene.with_members(card.members or ())}
        chosen = [card for card in cards if card.placement_id not in inside]
        if edge in ("top", "bottom"):
            moving = set(self.scene.with_members([card.placement_id for card in chosen]))
            seen = {placed.card.placement_id for placed in self.scene.layout() if placed.card.ends is None}
            others = [self.scene.level(name) for name in seen - moving]
            mine = [self.scene.level(name) for name in moving]
            # Only step past the others when that is still needed.
            if edge == "top":
                by = max(others) + 1 - min(mine) if others and min(mine) <= max(others) else 0
            else:
                by = min(others) - 1 - max(mine) if others and max(mine) >= min(others) else 0
            if by == 0:
                return refuse(f"Already at the {edge}")
        if by is None or int(by) == 0:
            return False
        for card in chosen:
            card.z += int(by)
        return True

    # Hide cards, or show them again.
    def _set_hidden(self, payload: dict) -> bool:
        cards = self._targets(payload)
        if not cards:
            return False
        for card in cards:
            card.hidden = bool(payload.get("hidden", True))
        return True

    # Take cards out of whatever group holds them, and drop groups that end up empty.
    def _leave_groups(self, names: set[str]) -> None:
        while names:
            emptied = set()
            for card in self.scene.cards:
                if card.members is None or not names & set(card.members):
                    continue
                card.members = tuple(name for name in card.members if name not in names)
                # A group that waits for the lines of a program stays.
                if not card.members and not card.extra.get(PLUG):
                    emptied.add(card.placement_id)
            self.scene.cards[:] = [card for card in self.scene.cards if card.placement_id not in emptied]
            # An empty group leaves its own outer group too.
            names = emptied

    # Put a frame around cards. The cards themselves do not move.
    def _group(self, payload: dict) -> bool | CommandResult:
        cards, group_id = self._targets(payload), payload.get("group_id")
        if cards is None or not self._is_free(group_id):
            return False
        # Relations follow their cards, so they are not grouped themselves.
        cards = [card for card in cards if card.ends is None]
        names = [card.placement_id for card in cards]
        # A card that sits inside another chosen group comes along with that group.
        inside = {
            name for card in cards if card.members is not None for name in self.scene.with_members(card.members)
        }
        members = tuple(name for name in dict.fromkeys(names) if name not in inside)
        if len(members) < 2:
            return refuse("Choose at least two cards to group (Ctrl+click adds a card)")
        remembered = self._levels()
        around = self.scene.groups_around()
        homes = {around[name].placement_id if name in around else None for name in members}
        # In the window of a group, cards that share a group stay in it, together with their new frame.
        home = self.scene.find_card(homes.pop()) if self._shown_group is not None and len(homes) == 1 else None
        if home is not None:
            home.members = (*(name for name in home.members if name not in members), str(group_id))
        else:
            self._leave_groups(set(members))
            # A group that got empty is gone, so relations let go of it.
            self._leave_relations(set(remembered))
        self.scene.cards.append(
            SceneCard(
                placement_id=str(group_id),
                x=min(card.x for card in cards),
                y=min(card.y for card in cards),
                w=FOLDED_W,
                h=FOLDED_H,
                label=str(payload.get("label") or "Group"),
                kind="group",
                representation_id="group",
                members=members,
            )
        )
        self._keep_levels(remembered)
        return True

    # Take cards one group further out. A card that leaves the last group is put beside the frame.
    def _leave_group(self, payload: dict) -> bool | CommandResult:
        cards = self._targets(payload)
        if not cards:
            return False
        remembered = self._levels()
        chosen = {card.placement_id for card in cards}
        left_any = False
        for card in cards:
            name, around = card.placement_id, self.scene.groups_around()
            group = around.get(name)
            # What sits in a group that was chosen too goes with that group.
            if group is None or group.placement_id in chosen:
                continue
            left_any = True
            x, y, w, _h = self.scene.bounds(group.placement_id)
            mine = self.scene.bounds(name)
            outer = around.get(group.placement_id)
            if outer is not None:
                outer.members = (*outer.members, name)
            group.members = tuple(one for one in group.members if one != name)
            if not group.members and not group.extra.get(PLUG):
                self._take_off({group.placement_id})
            else:
                place = (x + w + 40.0, mine[1])
                # Inside an outer group every place is taken by its frame, so just go beside the inner one.
                place = place if outer is not None else self.scene.free_spot(*place, *mine[2:])
                self._shift(name, place[0] - mine[0], place[1] - mine[1])
        if not left_any:
            return refuse("This card is not in a group")
        self._keep_levels(remembered)
        return True

    # Move one card and everything inside it.
    def _shift(self, placement_id: str, dx: float, dy: float) -> None:
        index = self.scene.index()
        for name in self.scene.with_members([placement_id]):
            index[name].x += dx
            index[name].y += dy

    # Put cards into a group that exists. Its frame grows around them.
    def _join_group(self, payload: dict) -> bool | CommandResult:
        cards, group = self._targets(payload), self.scene.find_card(payload.get("group_id"))
        if not cards or group is None or group.members is None:
            return False
        chosen = [card for card in cards if card.ends is None and card is not group]
        # A card that comes along inside another chosen group is not put in twice.
        inside = {name for card in chosen for name in self.scene.with_members(card.members or ())}
        if group.placement_id in inside:
            return refuse("A group cannot be put into itself")
        names = [
            card.placement_id
            for card in chosen
            if card.placement_id not in inside and card.placement_id not in group.members
        ]
        if not names:
            return refuse("Choose a group and at least one card that is not in it")
        remembered = self._levels()
        self._leave_groups(set(names))
        # A group that got empty is gone, so relations let go of it.
        self._leave_relations(set(remembered))
        group.members = (*group.members, *names)
        self._keep_levels(remembered)
        return True

    # Fold a group into one card, or open it again.
    def _set_collapsed(self, payload: dict) -> bool:
        card = self._target(payload, "group")
        if card is None:
            return False
        folding = bool(payload.get("collapsed", True))
        # The folded card appears where the frame's corner was.
        if folding and not card.collapsed:
            card.x, card.y = self.scene.effective_position(card.placement_id)
        card.collapsed = folding
        return True

    # Take the frame away and leave its members where they are.
    def _ungroup(self, payload: dict) -> bool:
        if self._target(payload, "group") is None:
            return False
        return self._remove({"placement_ids": [payload["placement_id"]]})

    # ---- real files ----

    # Find the card and the path of a file that is about to change, or the reason why it cannot.
    def _file_of(self, payload: dict) -> tuple[SceneCard, Path] | CommandResult:
        card = self._target(payload)
        if card is None or self.folder is None or card.kind not in ("file", "folder") or not card.source_path:
            return refuse("There is no file behind this card")
        if card.proxy is not None:
            return refuse("This file lives in another folder. Go to the source to change it.")
        path = Path(self.folder) / card.source_path
        if not os.path.lexists(path):
            return refuse(f"“{card.source_path}” is not there any more. Reload to see what is.")
        return card, path

    # Change the file last, after the cards: when it fails, the dispatcher puts the cards back.
    def _do_file_step(self, step: FileStep | FolderStep | TextStep | FilesStep) -> CommandResult:
        if step.target is not None and os.path.lexists(step.target):
            return refuse(f"There is already something called “{step.target.name}”. Nothing was changed.")
        try:
            step.do()
        except OSError as error:
            return refuse(explain(error))
        self._edits = (step,)
        self._pass_lock_on(step, 1)
        write_log(self.folder, step.words())
        refresh_links(self.folder, self.scene)
        return CommandResult(ok=True)

    # Save the new text of a file. Its card stays as it is.
    def _write_text(self, payload: dict) -> CommandResult:
        step, card = payload.get("step"), self._target(payload)
        if not isinstance(step, (TextStep, FilesStep)):
            return refuse("There is no text to write")
        if card is not None and card.proxy is not None:
            return refuse("This file lives in another folder. Go to the source to change it.")
        result = self._do_file_step(step)
        if result.ok and card is not None and isinstance(payload.get(PIECES), list):
            # The piece may be called differently now, so it is remembered anew, and undone together with its words.
            card.extra = {**card.extra, PIECES: payload[PIECES]}
        return result

    # Choose which pieces of files a card shows.
    def _set_pieces(self, payload: dict) -> bool | CommandResult:
        card, records = self._target(payload, PIECES), payload.get(PIECES)
        if card is None or not isinstance(records, list):
            return False
        if not records:
            return refuse("The last piece goes with its card")
        card.extra = {**card.extra, PIECES: records}
        return True

    # Give a file another name. Its card, groups and relations go on as before.
    def _rename_file(self, payload: dict) -> CommandResult:
        found, name = self._file_of(payload), str(payload.get("name") or "").strip()
        if isinstance(found, CommandResult):
            return found
        reason = bad_name(name)
        if reason is not None:
            return refuse(reason)
        card, source = found
        old, new = card.placement_id, f"{FILE_ID_PREFIX}{name}"
        target = source.with_name(name)
        if os.path.lexists(target) or not self._is_free(new):
            return refuse(f"There is already something called “{name}”. Nothing was changed.")
        # A name the user gave the card stays; the file's own name follows the file.
        if card.label == card.source_path:
            card.label = name
        self._follow_folder(card.source_path, name)
        card.placement_id, card.source_path = new, name
        self._call_differently(old, new)
        return self._do_file_step(FileStep("renamed", old, source, target, card_after=new))

    # Put a file into another folder. Its card leaves this canvas.
    def _move_file(self, payload: dict) -> CommandResult:
        found, wanted = self._file_of(payload), str(payload.get("folder") or "").strip()
        if isinstance(found, CommandResult):
            return found
        card, source = found
        place = (Path(self.folder) / Path(wanted).expanduser()).resolve()
        if not wanted or not place.is_dir() or SIDECAR_DIR in place.parts:
            return refuse(f"This is not a folder: “{wanted}”")
        if place == Path(self.folder).resolve():
            return refuse("The file is in this folder already")
        # A link is not the folder it leads to, so only its own place counts.
        if Path(self.folder).resolve() / source.name in (place, *place.parents):
            return refuse("A folder cannot be moved into itself")
        tied = tied_here(card.source_path, card.leads_to)
        if tied is not None:
            return refuse(tied)
        self._follow_folder(card.source_path, os.path.relpath(place / source.name, Path(self.folder).resolve()))
        self._take_off({card.placement_id})
        return self._do_file_step(FileStep("moved", card.placement_id, source, place / source.name))

    # Put a file in the desktop's trash.
    def _trash_file(self, payload: dict) -> CommandResult:
        found = self._file_of(payload)
        if isinstance(found, CommandResult):
            return found
        card, source = found
        self._take_off({card.placement_id})
        return self._do_file_step(FileStep("trashed", card.placement_id, source))

    # Copy a file to a folder or a new name. A copy in this folder gets its own card.
    def _copy_file(self, payload: dict) -> CommandResult:
        found, wanted = self._file_of(payload), str(payload.get("target") or "").strip()
        if isinstance(found, CommandResult):
            return found
        card, source = found
        if card.kind != "file":
            return refuse("Folders cannot be copied yet")
        target = Path(os.path.normpath(Path(self.folder) / Path(wanted).expanduser()))
        if not wanted or "\0" in wanted:
            return refuse("Say where the copy should go")
        if target.is_dir():
            target = target / source.name
        reason = bad_name(target.name)
        if reason is not None:
            return refuse(reason)
        if not target.parent.is_dir() or SIDECAR_DIR in target.parts:
            return refuse(f"This folder does not exist: “{target.parent}”")
        if target.parent.resolve() == Path(self.folder).resolve():
            name = f"{FILE_ID_PREFIX}{target.name}"
            if not self._is_free(name):
                return refuse(f"There is already something called “{target.name}”. Nothing was changed.")
            x, y = self.scene.free_spot(card.x + card.w + 40.0, card.y, card.w, card.h)
            look = card.representation_id
            self.scene.cards.append(
                SceneCard(name, x, y, card.w, card.h, target.name, "file", representation_id=look, source_path=target.name)
            )
        return self._do_file_step(FileStep("copied", card.placement_id, source, target))

    # Make a Unix link: to a file here, put in a typed place, or to a typed place, put here.
    def _make_link(self, payload: dict) -> CommandResult:
        if self.folder is None:
            return refuse("There is no folder to put a link in")
        here, wanted = Path(self.folder).resolve(), str(payload.get("path") or "").strip()
        if not wanted or "\0" in wanted:
            return refuse("Say where the link should go" if "placement_id" in payload else "Say what to link to")
        path = os.path.expanduser(wanted)
        if "placement_id" in payload:
            found = self._file_of(payload)
            if isinstance(found, CommandResult):
                return found
            card, source = found[0], here / found[0].source_path
            target = Path(os.path.normpath(here / path))
            # Inside a folder the link gets the name of the file.
            if target.is_dir():
                target = target / source.name
            if not target.parent.is_dir() or SIDECAR_DIR in target.parts:
                return refuse(f"This folder does not exist: “{target.parent}”")
            # Write the way as seen from the link, so that both can move together.
            text = os.path.relpath(source, target.parent.resolve())
            place = (card.x + card.w + 40.0, card.y)
        else:
            source = here / path
            if not os.path.exists(source):
                return refuse(f"There is nothing at “{wanted}”")
            text = os.path.normpath(path)
            target = here / self._free_link_name(here, Path(os.path.normpath(source)).name.lstrip(".") or "link")
            place = (_number(payload, "x") or 0.0, _number(payload, "y") or 0.0)
        reason = bad_name(target.name)
        if reason is not None:
            return refuse(reason)
        if target.parent.resolve() == here:
            name = f"{FILE_ID_PREFIX}{target.name}"
            if not self._is_free(name):
                return refuse(f"There is already something called “{target.name}”. Nothing was changed.")
            x, y = self.scene.free_spot(*place, LINK_W, LINK_H)
            kind = "folder" if source.is_dir() else "file"
            self.scene.cards.append(
                SceneCard(name, x, y, LINK_W, LINK_H, target.name, kind, representation_id="path_name", source_path=target.name, leads_to=text)
            )
        return self._do_file_step(FileStep("linked", str(payload.get("placement_id") or ""), source, target, text=text))

    # Make a new file or folder: an empty one at a place, or one with the words of a note, whose place it takes.
    def _make_file(self, payload: dict) -> CommandResult:
        name, note = str(payload.get("path") or "").strip(), self._target(payload, "note")
        if self.folder is None or (note is None and "placement_id" in payload):
            return refuse("There is no note to make a file of")
        reason = bad_name(name)
        if reason is not None:
            return refuse(reason)
        new, target = f"{FILE_ID_PREFIX}{name}", Path(self.folder) / name
        if os.path.lexists(target) or not self._is_free(new):
            return refuse(f"There is already something called “{name}”. Nothing was changed.")
        if note is None:
            place = _number(payload, "x"), _number(payload, "y")
            if None in place:
                return refuse("Say where the card should go")
            folder = bool(payload.get("folder"))
            self.scene.cards.append(SceneCard(new, *self.scene.free_spot(*place, LINK_W, LINK_H), LINK_W, LINK_H, name, "folder" if folder else "file", representation_id="path_name", source_path=name))
            return self._do_file_step(FileStep("made" if folder else "written", new, target, target))
        if note.proxy is not None:
            return refuse("This note lives on another canvas. Make a real copy of it first.")
        if note.extra.get(ARRIVED):
            return refuse(ARRIVED_REASON)
        if note.extra.get(WRITTEN):
            return refuse("This note shows what another program wrote, and that program would not find it any more")
        words = note.note_text or ""
        old = note.placement_id
        card = SceneCard(new, note.x, note.y, note.w, note.h, name, "file", representation_id="text_preview", source_path=name, z=note.z, letters=note.letters)
        self.scene.cards[:] = [card if one is note else one for one in self.scene.cards]
        self._call_differently(old, new)
        # A text file ends with the end of a line.
        return self._do_file_step(FileStep("written", new, target, target, text=words if not words or words.endswith("\n") else f"{words}\n"))

    # Let groups and relations follow a card to its new id.
    def _call_differently(self, old: str, new: str) -> None:
        for other in self.scene.cards:
            if other.members is not None:
                other.members = tuple(new if one == old else one for one in other.members)
            if other.ends is not None:
                other.ends = tuple(new if one == old else one for one in other.ends)

    # Find a name for a link that nothing here has yet.
    def _free_link_name(self, here: Path, name: str) -> str:
        stem, ending = os.path.splitext(name)
        free, number = name, 1
        while os.path.lexists(here / free) or not self._is_free(f"{FILE_ID_PREFIX}{free}"):
            free = f"{stem} link{f' {number}' if number > 1 else ''}{ending}"
            number += 1
        return free

    # Turn a group into a real folder with everything that is in it.
    def _make_folder(self, payload: dict) -> bool | CommandResult:
        group, name = self._target(payload, "group"), str(payload.get("name") or "").strip()
        if group is None or self.folder is None:
            return False
        reason = bad_name(name)
        if reason is not None:
            return refuse(reason)
        folder = Path(self.folder)
        if os.path.lexists(folder / name) or not self._is_free(f"{FILE_ID_PREFIX}{name}"):
            return refuse(f"There is already something called “{name}”. Nothing was changed.")
        # Folders that move along take the paths of links and portals with them.
        for card in real_files(self.scene, group.placement_id):
            if card.kind == "folder":
                self._follow_folder(card.source_path, os.path.join(name, card.source_path))
        try:
            step, here = plan(self.scene, folder, group, name, bool(payload.get("notes_as_files", True)))
        except NotPossible as reason:
            return refuse(str(reason))
        self.scene.cards[:] = here
        return self._do_file_step(step)

    # Let portals and links on this canvas follow a folder to its new path.
    def _follow_folder(self, old: str, new: str) -> None:
        # Give the new form of a path that lies in the folder, or None for all others.
        def moved(path: Any) -> str | None:
            if not path:
                return None
            home, wanted = os.path.realpath(self.folder), os.path.normpath(os.path.expanduser(str(path)))
            complete = os.path.isabs(wanted)
            parts = Path(os.path.relpath(wanted, home) if complete else wanted).parts
            if parts[:1] != (old,):
                return None
            # A complete path stays a complete one.
            return os.path.normpath(os.path.join(home if complete else "", new, *parts[1:]))

        around = self.scene.groups_around()
        # New dictionaries every time, because remembered steps still hold the old ones.
        for card in self.scene.cards:
            target = card.portal.get("target") if isinstance(card.portal, dict) else None
            # A path with a value in it follows when the value leads into the folder.
            path = moved(portal_target_path(filled(self.scene, card, around))) if isinstance(target, dict) else None
            if path is not None:
                card.portal = {**card.portal, "target": {**target, "path": path}}
            follow_files(card, moved)
            canvas = moved(card.proxy["canvas"]) if card.proxy is not None else None
            if canvas is not None:
                card.proxy = {**card.proxy, "canvas": canvas}

    # Which handler serves which command.
    _HANDLERS = {
        "move_placement": _move,
        "tidy_graph": _tidy_graph,
        "resize_placement": _resize,
        "add_note": _add_note,
        "add_portal": _add_portal,
        "add_link": _add_link,
        "set_mutability": _set_mutability,
        "set_note_text": _set_note_text,
        "set_representation": _set_representation,
        "set_label": _set_label,
        "set_values": _set_values,
        "set_every": _set_every,
        "set_part": _set_part,
        "set_scrolling": _set_scrolling,
        "add_drawing": _add_drawing,
        "set_drawing": _set_drawing,
        "align": _align,
        "paste_cards": _paste,
        "set_look": _set_look,
        "set_color": _set_color,
        "set_pieces": _set_pieces,
        "show_classes": _show_classes,
        "size_letters": _size_letters,
        "add_relation": _add_relation,
        "relate_across": _relate_across,
        "set_kind": _set_kind,
        "set_view": _set_view,
        "add_things": _add_things,
        "catch_lines": _catch_lines,
        "make_own": _make_own,
        "forget_changes": _forget_changes,
        "show_library": _show_library,
        "turn_relation": _turn_relation,
        "set_portal_target": _set_portal_target,
        "set_portal_projection": _set_portal_projection,
        "remove_placements": _remove,
        "set_hidden": _set_hidden,
        "change_level": _change_level,
        "group_placements": _group,
        "leave_group": _leave_group,
        "join_group": _join_group,
        "set_collapsed": _set_collapsed,
        "ungroup": _ungroup,
        "rename_file": _rename_file,
        "move_file": _move_file,
        "trash_file": _trash_file,
        "write_text": _write_text,
        "copy_file": _copy_file,
        "make_link": _make_link,
        "make_file": _make_file,
        "make_folder": _make_folder,
    }
