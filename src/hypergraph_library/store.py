# Reads and writes the library's file: whole or not at all, one program at a time, and never over something unread.

from __future__ import annotations

import fcntl
import json
import os
import shutil
import tempfile
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from hypergraph_library.model import Damaged

# The folder beside the things in which everything about them is kept.
SIDECAR_DIR = ".canvas"
LIBRARY_NAME = "hypergraph.json"
VERSION = 1

# How long to wait for another program that is just saving in the same folder, in seconds.
LOCK_WAIT = 2.0

# The folders that this thread keeps to itself right now.
_mine = threading.local()

# What tells one version of a file from another: slot on the disk, time of writing, size.
Stamp = tuple[int, int, int]


# Keep other programs from saving in a folder until this is done. The folder must exist.
@contextmanager
def locked(sidecar: Path) -> Iterator[None]:
    held = _mine.__dict__.setdefault("held", set())
    place = os.path.realpath(sidecar)
    # Who already has the folder need not wait for itself.
    if place in held:
        yield
        return
    handle = os.open(sidecar, os.O_RDONLY | os.O_DIRECTORY)
    try:
        deadline = time.monotonic() + LOCK_WAIT
        while True:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() > deadline:
                    raise OSError("another program does not let go of this canvas") from None
                time.sleep(0.005)
            except OSError:
                # Some network disks know no locks. Saving in one step still keeps the file whole.
                break
        held.add(place)
        yield
    finally:
        held.discard(place)
        # Closing the folder gives the lock back.
        os.close(handle)


# Describe a file closely enough to notice when somebody else writes it, or None when it is not there.
def stamp_of(path: Path) -> Stamp | None:
    try:
        info = path.stat()
    except OSError:
        return None
    return (info.st_ino, info.st_mtime_ns, info.st_size)


# Write a text in one step, so nobody ever sees half of it.
def write_text(target: Path, text: str) -> None:
    # Write the finished text to a temp file first, then swap it in one step.
    handle_fd, temp_path = tempfile.mkstemp(dir=target.parent, prefix=f"{target.stem}-", suffix=target.suffix)
    try:
        with os.fdopen(handle_fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(temp_path, target)
    except BaseException:
        # Remove the half-written temp file so a crash cannot leave debris behind.
        Path(temp_path).unlink(missing_ok=True)
        raise


# Give a file a second name that nobody uses yet, so writing over it loses nothing.
def keep_copy(path: Path, name: str) -> Path:
    target, number = path.with_name(f"{name}.json"), 1
    while target.exists():
        number += 1
        target = path.with_name(f"{name}-{number}.json")
    try:
        os.link(path, target)
    except OSError:
        # Some disks know no second names; a copy does the same job.
        shutil.copy2(path, target)
    return target


# Refuse NaN and infinity, which are no values here.
def _refuse_constant(name: str) -> float:
    raise ValueError(f"{name} is not a usable number")


# Turn the bytes of a library into its document, or say why that cannot be done.
def read_library(content: bytes) -> dict[str, Any]:
    try:
        document = json.loads(content.decode("utf-8"), parse_constant=_refuse_constant)
    except (ValueError, RecursionError) as error:
        raise Damaged(f"{LIBRARY_NAME} cannot be read: {error}") from error
    if not isinstance(document, dict):
        raise Damaged(f"{LIBRARY_NAME} is not a library")
    if document.get("version") != VERSION:
        raise Damaged(f"{LIBRARY_NAME} has version {document.get('version')!r}, and only {VERSION} is known here")
    for section in ("edges", "things", "kinds"):
        if not isinstance(document.get(section, []), list):
            raise Damaged(f"the {section} of {LIBRARY_NAME} are damaged")
    return document


# Write a document as text with one line for each relation, group, thing and kind.
def text_of(document: dict[str, Any]) -> str:
    parts = []
    for key, value in document.items():
        if key in ("edges", "things", "kinds") and value:
            lines = ",\n".join(f"    {json.dumps(one, ensure_ascii=False, allow_nan=False)}" for one in value)
            shown = f"[\n{lines}\n  ]"
        else:
            shown = json.dumps(value, ensure_ascii=False, allow_nan=False)
        parts.append(f"  {json.dumps(key, ensure_ascii=False)}: {shown}")
    return "{\n" + ",\n".join(parts) + "\n}\n"
