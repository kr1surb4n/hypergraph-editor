# Asks another process what stands out among the relations, so that the window goes on while the big libraries work.

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import hypergraph_library
from hypergraph_library.whole import BETWEEN, Joined, Named, Whole, id_from, whole_of
from workspace_shell_dpg.class_cards import diagram_in
from workspace_shell_dpg.names import short_name
from workspace_shell_dpg.flow import is_pipe
from workspace_shell_dpg.relations import address_of
from workspace_shell_dpg.scene import Scene

# After so many seconds nobody waits any longer.
LONGEST_WAIT = 120.0


# Bring together what is on a canvas now, saved or not, and what the folders below have saved.
def whole_from(folder: Path, scene: Scene) -> Whole:
    below = whole_of(folder)
    # What this folder has saved may be older than the canvas, so only the others count.
    edges = {name: edge for name, edge in below.edges.items() if BETWEEN in name}
    things = {name: thing for name, thing in below.things.items() if BETWEEN in name}
    index = scene.index() | {card.placement_id: card for card in scene.inherited}
    for card in scene.everything():
        # A pipe says how a program gets its lines, and nothing about the things.
        # The frame of a class diagram is only a view of the code.
        if (card.ends is None and card.members is None) or is_pipe(card) or diagram_in(card) is not None:
            continue
        ends = [id_from(folder, address_of(folder, index[name])) for name in card.ends or card.members if name in index]
        ends += [id_from(folder, (Path(place), element)) for place, element, _shown in card.away]
        edges[card.placement_id] = Joined(card.label, "relation" if card.ends is not None else "group", tuple(dict.fromkeys(ends)))
        for name in card.ends or card.members:
            if name in index and index[name].ends is None:
                things[id_from(folder, address_of(folder, index[name]))] = Named(short_name(index[name]), index[name].kind)
    # Only what something joins is looked at.
    used = {end for edge in edges.values() for end in edge.ends}
    return Whole({name: thing for name, thing in things.items() if name in used}, edges, below.damaged)


class Analysing:
    # One question that another process works on.
    def __init__(self, folder: Path, whole: Whole):
        self.folder, self.damaged = folder, whole.damaged
        self._began = time.monotonic()
        self._question, self._answer = tempfile.TemporaryFile("w+", encoding="utf-8"), tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace")
        json.dump(whole.as_record(), self._question)
        self._question.seek(0)
        source = Path(hypergraph_library.__path__[0]).parent
        environment = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, (str(source), os.environ.get("PYTHONPATH"))))}
        # It starts in a folder of ours, because Python would take files of the current one for its own modules.
        self._process = subprocess.Popen([sys.executable, "-m", "hypergraph_library.analysis"], stdin=self._question, stdout=self._answer, stderr=subprocess.DEVNULL, cwd=source, env=environment)

    # Give the answer when it is there: findings, or a problem. None means that it is still working.
    def answer(self) -> dict[str, Any] | None:
        if self._process.poll() is None:
            if time.monotonic() - self._began < LONGEST_WAIT:
                return None
            self.stop()
            return {"problem": f"The analysis took longer than {LONGEST_WAIT:.0f} seconds and was stopped. Try it in a smaller folder."}
        self._answer.seek(0)
        try:
            found = json.loads(self._answer.read())
        except ValueError:
            found = {"problem": f"The analysis ended without an answer (code {self._process.returncode})"}
        self._close()
        return found

    # End it, whatever it is doing.
    def stop(self) -> None:
        if self._process.poll() is None:
            self._process.kill()
            self._process.wait()
        self._close()

    # Close the files between the two.
    def _close(self) -> None:
        self._question.close()
        self._answer.close()
