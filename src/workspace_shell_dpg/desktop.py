# Knows what the system knows about files: their types, the programs that open them, and their icons.
# All desktops on Linux keep this in the same places, as freedesktop.org describes them.

from __future__ import annotations

import atexit
import fnmatch
import io
import os
import re
import shlex
import shutil
import subprocess
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

FOLDER, WORDS, BYTES = "inode/directory", "text/plain", "application/octet-stream"
# Icons are drawn once with this many dots at each side.
ICON_SIDE = 48
MOST_ICON_BYTES = 1_000_000


@dataclass(frozen=True)
class Program:
    # A program of the system: how its file is called, its name, the words that start it, and whether it needs a terminal.
    id: str
    name: str
    words: str
    terminal: bool = False
    types: tuple[str, ...] = ()
    # It opens files, but does not want to be offered.
    quiet: bool = False


# Read a file that may not be there.
def _text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


# Read one part of a file with parts in brackets, as names and values.
def _part(text: str, wanted: str) -> dict[str, str]:
    found, inside = {}, False
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("["):
            inside = line == f"[{wanted}]"
        elif inside and "=" in line and not line.startswith("#"):
            name, _sign, value = line.partition("=")
            found.setdefault(name.strip(), value.strip())
    return found


# Split a list of names at its signs.
def _names(value: str) -> list[str]:
    return [one.strip() for one in value.split(";") if one.strip()]


class Desktop:
    # Read what the system says, each part when it is needed first. Without a theme the system is asked for it.
    def __init__(self, env: Mapping[str, str], theme: str | None = None):
        self.env = dict(env)
        self._theme = theme
        self._icons: dict[str, Path | None] = {}
        self._seen: dict[Path, Path | None] = {}
        self._place: Path | None = None
        self._programs: dict[str, Program] | None = None
        self._choices: tuple[dict[str, list[str]], dict[str, list[str]], dict[str, set[str]]] | None = None
        self._globs: tuple[dict[str, str], dict[str, str], list[tuple[str, str]]] | None = None
        self._above: dict[str, list[str]] | None = None

    # List the folders in which the system keeps things, those of the user first.
    def _data(self) -> list[Path]:
        home = self.env.get("XDG_DATA_HOME") or os.path.join(self.env.get("HOME", "/"), ".local/share")
        others = self.env.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share")
        return [Path(one) for one in (home, *others.split(":")) if one]

    # List the folders with choices, those of the user first.
    def _config(self) -> list[Path]:
        home = self.env.get("XDG_CONFIG_HOME") or os.path.join(self.env.get("HOME", "/"), ".config")
        return [Path(one) for one in (home, *self.env.get("XDG_CONFIG_DIRS", "/etc/xdg").split(":")) if one]

    # ---- types ----

    # Read which names mean which types: whole names, endings, and patterns. The heavier rule wins, then the first.
    def _read_globs(self) -> tuple[dict[str, str], dict[str, str], list[tuple[str, str]]]:
        rules = []
        for number, folder in enumerate(self._data()):
            for line in _text(folder / "mime/globs2").splitlines():
                parts = line.split(":")
                if len(parts) >= 3 and parts[0].isdigit():
                    rules.append((-int(parts[0]), number, parts[1], parts[2]))
        whole, endings, patterns = {}, {}, []
        for _weight, _number, kind, glob in sorted(rules, key=lambda rule: rule[:2]):
            bare = glob[2:]
            if glob.startswith("*.") and not re.search(r"[*?\[]", bare):
                # Endings in big letters are only for those who write them so.
                endings.setdefault(bare, kind)
            elif re.search(r"[*?\[]", glob):
                patterns.append((glob, kind))
            else:
                whole.setdefault(glob, kind)
        return whole, endings, patterns

    # Say of which type a file is: by its name, and when that says nothing by its first bytes.
    def type_of(self, path: Path) -> str:
        if path.is_dir():
            return FOLDER
        if self._globs is None:
            self._globs = self._read_globs()
        whole, endings, patterns = self._globs
        for name in (path.name, path.name.lower()):
            if name in whole:
                return whole[name]
            # The longest ending counts: ".tar.gz" before ".gz".
            parts = name.split(".")
            for number in range(1, len(parts)):
                if (ending := ".".join(parts[number:])) in endings:
                    return endings[ending]
            for glob, kind in patterns:
                if fnmatch.fnmatchcase(name, glob):
                    return kind
        try:
            with open(path, "rb") as file:
                began = file.read(4096)
        except OSError:
            return BYTES
        if began.startswith(b"SQLite format 3\0"):
            return "application/vnd.sqlite3"
        return BYTES if b"\0" in began else WORDS

    # List a type and the more general ones above it.
    def _types(self, kind: str) -> list[str]:
        if self._above is None:
            self._above = {}
            for folder in self._data():
                for line in _text(folder / "mime/subclasses").splitlines():
                    if len(parts := line.split()) == 2:
                        self._above.setdefault(parts[0], []).append(parts[1])
        found = [kind]
        for one in found:
            found += [above for above in self._above.get(one, []) if above not in found]
        return [*found, *([WORDS] if kind.startswith("text/") and WORDS not in found else [])]

    # ---- programs ----

    # Read all programs. Of two with the same name the one of the user counts.
    def _read_programs(self) -> dict[str, Program]:
        found: dict[str, Program | None] = {}
        for folder in self._data():
            place = folder / "applications"
            for path in sorted(place.rglob("*.desktop")) if place.is_dir() else ():
                name = path.relative_to(place).as_posix().replace("/", "-")
                if name in found:
                    continue
                said = _part(_text(path), "Desktop Entry")
                found[name] = None
                if said.get("Type", "Application") != "Application" or said.get("Hidden") == "true" or not said.get("Exec"):
                    continue
                words = self._split(said["Exec"])
                if not words or self._which(said.get("TryExec") or words[0]) is None:
                    continue
                found[name] = Program(name, said.get("Name", name), said["Exec"], said.get("Terminal") == "true", tuple(_names(said.get("MimeType", ""))), said.get("NoDisplay") == "true")
        return {name: one for name, one in found.items() if one is not None}

    # Find a program by its name or path.
    def _which(self, name: str) -> str | None:
        return shutil.which(name, path=self.env.get("PATH", ""))

    # Split the words that start a program. Broken ones start nothing.
    def _split(self, words: str) -> list[str]:
        try:
            return shlex.split(words)
        except ValueError:
            return []

    # Read which programs the user and the system chose: the usual ones, those that were added, and those taken away.
    def _read_choices(self) -> tuple[dict[str, list[str]], dict[str, list[str]], dict[str, set[str]]]:
        usual, added, removed = {}, {}, {}
        names = [f"{one.lower()}-mimeapps.list" for one in self.env.get("XDG_CURRENT_DESKTOP", "").split(":") if one]
        for folder in (*self._config(), *(one / "applications" for one in self._data())):
            for name in (*names, "mimeapps.list"):
                text = _text(folder / name)
                for part, kept in (("Default Applications", usual), ("Added Associations", added)):
                    for kind, value in _part(text, part).items():
                        kept.setdefault(kind, []).extend(_names(value))
                for kind, value in _part(text, "Removed Associations").items():
                    removed.setdefault(kind, set()).update(_names(value))
        return usual, added, removed

    # List the programs for a file or a folder, the usual one first.
    def programs_for(self, path: Path) -> list[Program]:
        if self._programs is None:
            self._programs = self._read_programs()
        if self._choices is None:
            self._choices = self._read_choices()
        usual, added, removed = self._choices
        found: dict[str, Program] = {}
        for kind in self._types(self.type_of(path)):
            chosen = [name for name in (*usual.get(kind, []), *added.get(kind, [])) if name in self._programs]
            able = [one.id for one in self._programs.values() if kind in one.types and one.id not in removed.get(kind, ()) and not one.quiet]
            for name in (*chosen, *able):
                found.setdefault(name, self._programs[name])
        # Some programs are there twice under one name; the first one is enough.
        return list({one.name: one for one in reversed(found.values())}.values())[::-1]

    # Give the words that open a file with a program.
    def words_for(self, program: Program, path: Path) -> list[str]:
        words, given = [], False
        for word in self._split(program.words):
            if word in ("%f", "%F", "%u", "%U"):
                words.append(str(path) if word in ("%f", "%F") else path.as_uri())
                given = True
            elif word in ("%i", "%c", "%k", "%d", "%D", "%n", "%N", "%v", "%m"):
                continue
            else:
                # The sign may also stand inside of a word, such as "--file=%f".
                for sign, value in (("%f", str(path)), ("%F", str(path)), ("%u", path.as_uri()), ("%U", path.as_uri())):
                    if sign in word:
                        word, given = word.replace(sign, value), True
                        break
                words.append(word.replace("%%", "%") if str(path) not in word else word)
        words += [] if given else [str(path)]
        if not program.terminal:
            return words
        for name, sign in (("xdg-terminal-exec", []), ("x-terminal-emulator", ["-e"]), ("gnome-terminal", ["--"]), ("konsole", ["-e"]), ("xterm", ["-e"])):
            if (terminal := self._which(name)) is not None:
                return [terminal, *sign, *words]
        raise OSError(f"{program.name} needs a terminal, and none was found")

    # Open a file with a program that lives on by itself.
    def start(self, program: Program, path: Path) -> None:
        folder = path if path.is_dir() else path.parent
        # The first process ends at once, so that nothing is left waiting for the editor.
        subprocess.Popen(self.words_for(program, path), cwd=folder, env=self.env, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # ---- icons ----

    # Ask which icons the user chose.
    def _chosen_theme(self) -> str:
        if self._theme is None:
            said = ""
            try:
                asked = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "icon-theme"], env=self.env, capture_output=True, text=True, timeout=2)
                said = asked.stdout.strip().strip("'")
            except (OSError, subprocess.SubprocessError):
                pass
            self._theme = said or next((name for folder in self._config() for version in ("4.0", "3.0") if (name := _part(_text(folder / f"gtk-{version}/settings.ini"), "Settings").get("gtk-icon-theme-name"))), "Adwaita")
        return self._theme

    # List the folders of the chosen icons and of those that they build on, the best size first.
    @lru_cache(maxsize=1)
    def _icon_folders(self) -> list[Path]:
        bases = [*(one / "icons" for one in self._data()), Path(self.env.get("HOME", "/")) / ".icons"]
        themes, found = [self._chosen_theme()], []
        for theme in themes:
            for base in bases:
                text = _text(base / theme / "index.theme")
                said = _part(text, "Icon Theme")
                themes += [name.strip() for name in said.get("Inherits", "").split(",") if name.strip() and name.strip() not in themes]
                sized = []
                for name in said.get("Directories", "").split(","):
                    if not re.search(r"mime|places", name) or "symbolic" in name:
                        continue
                    size = _part(text, name.strip()).get("Size", "0")
                    sized.append((0 if "scalable" in name else abs(int(size) - ICON_SIDE) if size.isdigit() else 999, base / theme / name.strip()))
                found += [folder for _far, folder in sorted(sized) if folder.is_dir()]
        return found

    # Give a small picture for a file or a folder, or None when the system has none.
    def icon_of(self, path: Path) -> Path | None:
        # Cards ask each time they are drawn, so the disk is asked only once for each of them.
        if path not in self._seen:
            if len(self._seen) > 10_000:
                self._seen.clear()
            kind = self.type_of(path)
            if kind not in self._icons:
                self._icons[kind] = self._draw_icon(kind)
            self._seen[path] = self._icons[kind]
        return self._seen[path]

    # Find the icon of a type and draw it small.
    def _draw_icon(self, kind: str) -> Path | None:
        general = {}
        for folder in reversed(self._data()):
            general |= dict(line.split(":", 1) for line in _text(folder / "mime/generic-icons").splitlines() if ":" in line)
        names = ["folder"] if kind == FOLDER else [name for one in self._types(kind) for name in (one.replace("/", "-"), general.get(one, ""), f"{one.partition('/')[0]}-x-generic") if name]
        folders = self._icon_folders()
        source = next((path for name in names for folder in folders for ending in (".svg", ".png") if (path := folder / f"{name}{ending}").is_file()), None)
        if source is None:
            return None
        try:
            return self._small(source, kind)
        except (OSError, ValueError, ImportError):
            return None

    # Draw an icon with few dots and keep it as long as the program runs.
    def _small(self, source: Path, kind: str) -> Path | None:
        from PIL import Image

        if source.stat().st_size > MOST_ICON_BYTES:
            return None
        data = source.read_bytes()
        if source.suffix == ".svg":
            import resvg_py

            data = bytes(resvg_py.svg_to_bytes(svg_string=data.decode("utf-8", errors="replace"), width=ICON_SIDE, height=ICON_SIDE))
        if self._place is None:
            self._place = Path(tempfile.mkdtemp(prefix="hypergraph-icons-"))
            atexit.register(shutil.rmtree, self._place, ignore_errors=True)
        target = self._place / f"{kind.replace('/', '-')}.png"
        with Image.open(io.BytesIO(data)) as image:
            image.convert("RGBA").resize((ICON_SIDE, ICON_SIDE)).save(target)
        return target


# Know the system on which the editor runs.
@lru_cache(maxsize=1)
def desktop() -> Desktop:
    return Desktop(os.environ)
