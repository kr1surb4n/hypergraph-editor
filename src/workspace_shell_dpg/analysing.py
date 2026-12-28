# Asks another process about the whole hypergraph: what stands out, or where everything lies in space. The window goes on meanwhile.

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
from hypergraph_library import Damaged, Library
from hypergraph_library.whole import Joined, Named, Whole, id_from
from workspace_shell_dpg.across import FAR
from workspace_shell_dpg.class_cards import diagram_in
from workspace_shell_dpg.names import short_name
from workspace_shell_dpg.flow import is_pipe
from workspace_shell_dpg.relations import address_of
from workspace_shell_dpg.scene import Scene

# After so many seconds nobody waits any longer.
LONGEST_WAIT = 120.0


# Bring together what is on a canvas now, saved or not.
def whole_from(folder: Path, scene: Scene) -> Whole:
    edges, things = {}, {}
    # Things without a card were written by other programs. The library knows their names.
    unknown: set[str] = set()
    index = scene.index() | {card.placement_id: card for card in scene.inherited}
    for card in scene.everything():
        # A pipe says how a program gets its lines, and nothing about the things.
        # The frame of a class diagram is only a view of the code.
        if (card.ends is None and card.members is None) or is_pipe(card) or diagram_in(card) is not None:
            continue
        joined = [name for name in card.ends or card.members if name in index or not name.startswith(FAR)]
        unknown.update(name for name in joined if name not in index)
        ends = [id_from(folder, address_of(folder, index[name])) if name in index else name for name in joined]
        ends += [id_from(folder, (Path(place), element)) for place, element, _shown in card.away]
        edges[card.placement_id] = Joined(card.label, "relation" if card.ends is not None else "group", tuple(dict.fromkeys(ends)))
        for name in card.ends or card.members:
            if name in index and index[name].ends is None:
                things[id_from(folder, address_of(folder, index[name]))] = Named(short_name(index[name]), index[name].kind)
    if unknown:
        try:
            things |= {one.id: Named(one.name, one.kind) for one in Library(folder).things() if one.id in unknown}
        except Damaged:
            # Their ids have to do.
            pass
    return Whole(things, edges)


class Asking:
    # One question that another process works on. It looks through the folders below as well, because that can take long.
    def __init__(self, program: str, folder: Path, whole: Whole, **more: Any):
        self.folder = folder
        self._began = time.monotonic()
        self._question, self._answer = tempfile.TemporaryFile("w+", encoding="utf-8"), tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace")
        json.dump({"whole": whole.as_record(), "below": str(folder), **more}, self._question)
        self._question.seek(0)
        source = Path(hypergraph_library.__path__[0]).parent
        environment = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, (str(source), os.environ.get("PYTHONPATH"))))}
        # It starts in a folder of ours, because Python would take files of the current one for its own modules.
        self._process = subprocess.Popen([sys.executable, "-m", f"hypergraph_library.{program}"], stdin=self._question, stdout=self._answer, stderr=subprocess.DEVNULL, cwd=source, env=environment)

    # Give the answer when it is there: findings, or a problem. None means that it is still working.
    def answer(self) -> dict[str, Any] | None:
        if self._process.poll() is None:
            if time.monotonic() - self._began < LONGEST_WAIT:
                return None
            self.stop()
            return {"problem": f"It took longer than {LONGEST_WAIT:.0f} seconds and was stopped. Try it in a smaller folder."}
        self._answer.seek(0)
        try:
            found = json.loads(self._answer.read())
        except ValueError:
            found = {"problem": f"It ended without an answer (code {self._process.returncode})"}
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
