"""Downloads code of another project for the demo, and arranges its canvases.

    python examples/get_sources.py django|bash FOLDER

FOLDER is the part of the demo that shows it. Only a few files are kept, with their licence.
"""

import hashlib
import io
import sys
import tarfile
import urllib.request
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path, PurePosixPath

from build_demo import SOURCE_CANVASES

# No archive that is wanted here is bigger.
MOST_BYTES = 40_000_000


@dataclass(frozen=True)
class Source:
    # One archive of another project: where it is, what it must be, and which of its files are wanted.
    name: str
    url: str
    sha256: str
    # The folder in which everything lies in the archive.
    top: str
    # The wanted files as patterns, and the folder that they go to.
    wanted: tuple[str, ...]
    into: str


_C_FILES = ("alias", "array", "copy_cmd", "dispose_cmd", "error", "hashlib", "list", "make_cmd", "stringlib", "unwind_prot", "xmalloc")

SOURCES = {
    "django": Source(
        "Django 5.2.9",
        "https://files.pythonhosted.org/packages/eb/1c/188ce85ee380f714b704283013434976df8d3a2df8e735221a02605b6794/django-5.2.9.tar.gz",
        "16b5ccfc5e8c27e6c0561af551d2ea32852d7352c67d452ae3e76b4f6b2ca495",
        "django-5.2.9/django",
        ("../LICENSE", "__init__.py", "forms/*.py", "dispatch/*.py", "dispatch/license.txt", "core/__init__.py", "core/paginator.py", "core/validators.py"),
        "django",
    ),
    "bash": Source(
        "GNU bash 5.3",
        "https://ftp.gnu.org/gnu/bash/bash-5.3.tar.gz",
        "0d5cd86965f869a26cf64f4b71be7b96f90a3ba8b3d74e27e8e9d9d5550f31ba",
        "bash-5.3",
        ("COPYING", "command.h", *(f"{name}.[ch]" for name in _C_FILES)),
        "bash",
    ),
}


# Get an archive and make sure that it is the right one.
def download(source: Source) -> bytes:
    print(f"Downloading {source.name} …", flush=True)
    try:
        with urllib.request.urlopen(source.url, timeout=30) as answer:
            data = answer.read(MOST_BYTES + 1)
    except OSError as error:
        raise SystemExit(f"It could not be downloaded: {getattr(error, 'reason', None) or error}") from None
    if hashlib.sha256(data).hexdigest() != source.sha256:
        raise SystemExit("What came is not the expected archive, so nothing of it is used.")
    return data


# Say where a file of the archive goes, or give None when it is not wanted.
def place_of(source: Source, name: str) -> str | None:
    path = PurePosixPath(name)
    for pattern in source.wanted:
        # The licence may lie one folder above the rest.
        above = pattern.startswith("../")
        whole = PurePosixPath(source.top).parent / pattern[3:] if above else PurePosixPath(source.top) / pattern
        if path.parent == whole.parent and fnmatch(path.name, whole.name):
            return path.name if above else str(path.relative_to(source.top))
    return None


# Read the wanted files out of an archive.
def unpack(source: Source, data: bytes) -> dict[str, bytes]:
    files = {}
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for member in archive:
            place = place_of(source, member.name) if member.isfile() else None
            if place is not None:
                files[place] = archive.extractfile(member).read()
    return files


# Download a project into its part of the demo and arrange it.
def get(name: str, folder: Path) -> None:
    source = SOURCES[name]
    home = folder / source.into
    # Somebody may have changed the files, so they are never written over.
    if any(one.is_file() and ".canvas" not in one.parts for one in home.rglob("*")):
        raise SystemExit(f"{source.name} is here already.")
    files = unpack(source, download(source))
    for place, data in files.items():
        (home / place).parent.mkdir(parents=True, exist_ok=True)
        (home / place).write_bytes(data)
    print("Arranging the canvases …", flush=True)
    SOURCE_CANVASES[name](home)
    print(f"{source.name} is here: {len(files)} files, with their licence.")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in SOURCES:
        raise SystemExit(__doc__)
    get(sys.argv[1], Path(sys.argv[2]).resolve())
