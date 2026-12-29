# Makes pictures of PDF pages, films and sounds with the help of other programs. A damaged file can only end those.

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import tempfile
import threading
from pathlib import Path

from PIL import Image, ImageDraw

from workspace_shell_dpg.page import Page, Reel, say
from workspace_shell_dpg.text_layout import load_note_font

PDF = (".pdf",)
MEDIA = (
    ".mp4", ".m4v", ".mkv", ".webm", ".mov", ".avi", ".mpg", ".mpeg", ".wmv", ".flv", ".ogv", ".3gp",
    ".mp3", ".wav", ".flac", ".ogg", ".oga", ".opus", ".m4a", ".aac", ".wma", ".aif", ".aiff",
)

# A program may take so long, in seconds, and so much memory.
TOOL_TIME = 20.0
TOOL_MEMORY = 4_000_000_000

# The longest side of a picture of a page, and the size of one picture of a film.
PDF_SIDE = 1024
SHOT = (320, 180)
# The curve of a sound, and how much of a long one is listened to, in seconds.
CURVE = (960, 240)
MOST_SOUND = 3600


class NotDone(Exception):
    # Says why another program could not do its work.
    pass


# The programs that work right now, so that they can be ended with the window.
_working: set[subprocess.Popen] = set()
_lock = threading.Lock()


# Run a program and give what it says. It gets a limited time and limited memory. Browsers reserve far more than they use, so they are free of the second.
def run_tool(command: list[str], limit: float = TOOL_TIME, needs: str = "", free: bool = False) -> bytes:
    if shutil.which(command[0]) is None:
        raise NotDone(f"To see this, install {needs or command[0]}")
    guard = ["prlimit", f"--as={TOOL_MEMORY}"] if shutil.which("prlimit") and not free else []
    process = subprocess.Popen(
        [*guard, *command],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env={**os.environ, "LC_ALL": "C.UTF-8"},
        start_new_session=True,
    )
    with _lock:
        _working.add(process)
    try:
        said, complained = process.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        _end(process)
        process.communicate()
        raise NotDone("It takes too long") from None
    finally:
        with _lock:
            _working.discard(process)
    if process.returncode:
        reason = complained.decode("utf-8", errors="replace").strip().split("\n")[-1]
        # The place of the file is known already, and it would hide the reason.
        for word in command:
            if "/" in word:
                reason = reason.replace(f"{word}: ", "")
        raise NotDone(reason[-200:] or f"{command[0]} ended with an error")
    return said


# End a program and everything it started.
def _end(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


# End all programs that still work.
def end_tools() -> None:
    with _lock:
        for process in _working:
            _end(process)


# Name a new picture in a folder for temporary files.
def _new_picture(place: Path) -> Path:
    handle, name = tempfile.mkstemp(suffix=".png", dir=place)
    os.close(handle)
    return Path(name)


# ---- PDF ----


# Make a picture of one page of a PDF.
def read_pdf(path: Path, part: int, place: Path) -> Page:
    facts = {}
    for line in run_tool(["pdfinfo", str(path)], needs="poppler-utils").decode("utf-8", errors="replace").split("\n"):
        name, _colon, value = line.partition(":")
        facts.setdefault(name, value.strip())
    parts = int(facts.get("Pages", "")) if facts.get("Pages", "").isdigit() else 1
    part = max(1, min(part, max(1, parts)))
    picture = _new_picture(place)
    # The program adds the ending itself.
    run_tool(
        ["pdftoppm", "-f", str(part), "-l", str(part), "-singlefile", "-png", "-scale-to", str(PDF_SIDE), str(path), str(picture.with_suffix(""))],
        needs="poppler-utils",
    )
    title = f" · {facts['Title']}" if facts.get("Title") else ""
    return Page((say(f"Page {part} of {parts}{title}"),), image=picture, part=part, parts=parts, part_name="page")


# ---- films and sounds ----


# Write a length as people do.
def _length(seconds: float) -> str:
    whole = round(seconds)
    hours, minutes = whole // 3600, whole // 60 % 60
    return f"{hours}:{minutes:02d}:{whole % 60:02d}" if hours else f"{minutes}:{whole % 60:02d}"


# Read a number that a program wrote, or take 0.
def _number(text: object) -> float:
    try:
        number = float(str(text))
    except ValueError:
        return 0.0
    return number if 0 <= number < 1e9 else 0.0


# Show the facts about a film or a sound, and make a picture of it.
def read_media(path: Path, _part: int, place: Path) -> Page:
    # Only files may be read, so that a list of addresses in disguise leads nowhere.
    source = ["-protocol_whitelist", "file", "-i", f"file:{path}"]
    said = run_tool(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", *source], needs="ffmpeg")
    facts = json.loads(said)
    streams, about = facts.get("streams", []), facts.get("format", {})
    length = _number(about.get("duration"))
    # The cover of a record is no film.
    films = [one for one in streams if one.get("codec_type") == "video" and not one.get("disposition", {}).get("attached_pic")]
    sounds = [one for one in streams if one.get("codec_type") == "audio"]
    if not films and not sounds:
        raise NotDone("There is no film and no sound in it")
    parts = [_length(length)] if length else []
    if films:
        parts += [f"{films[0].get('width')} × {films[0].get('height')}"]
    parts += [str(one[0].get("codec_name")) for one in (films, sounds) if one]
    rows = [say(" · ".join(parts))]
    # Some formats keep the names with the sound itself, and some write them in capitals.
    tags = {str(name).lower(): str(value) for one in (*sounds[:1], about) for name, value in one.get("tags", {}).items()}
    named = " · ".join(tags[name] for name in ("artist", "title") if tags.get(name))
    if named:
        rows.append(say(named, "text"))
    picture = _new_picture(place)
    if films:
        _shots(source, length, picture, place)
    else:
        # Longer sounds would take too long, and that is said.
        if length > MOST_SOUND:
            rows.append(say("The curve shows the first hour"))
        curve = f"aformat=channel_layouts=mono,showwavespic=s={CURVE[0]}x{CURVE[1]}:colors=0x6FBF9A"
        run_tool(
            ["ffmpeg", "-v", "error", "-nostdin", "-y", "-t", str(MOST_SOUND), *source, "-filter_complex", f"[0:a:0]{curve}", "-frames:v", "1", f"file:{picture}"],
            needs="ffmpeg",
        )
    return Page(tuple(rows), image=picture, reel=Reel(length, bool(films), bool(sounds)))


# Take six pictures from beginning to end and lay them out in two rows.
def _shots(source: list[str], length: float, picture: Path, place: Path) -> None:
    # The very end is often black or missing. A film without a length shows only its beginning.
    moments = [length * (number + 0.5) / 6 for number in range(6)] if length >= 1 else [0.0]
    size = f"scale={SHOT[0]}:{SHOT[1]}:force_original_aspect_ratio=decrease,pad={SHOT[0]}:{SHOT[1]}:(ow-iw)/2:(oh-ih)/2:color=black"
    shots, trouble = [], NotDone("There is no picture in it")
    one = _new_picture(place)
    for moment in moments:
        one.write_bytes(b"")
        try:
            run_tool(["ffmpeg", "-v", "error", "-nostdin", "-y", "-threads", "2", "-ss", f"{moment:.2f}", *source, "-frames:v", "1", "-vf", size, "-update", "1", f"file:{one}"], needs="ffmpeg")
            with Image.open(one) as image:
                shots.append((moment, image.convert("RGB")))
        except NotDone as error:
            trouble = error
        except OSError:
            # After the last picture of a film nothing is written.
            continue
    one.unlink(missing_ok=True)
    if not shots:
        raise trouble
    wide = 3 if len(shots) > 1 else 1
    sheet = Image.new("RGB", (SHOT[0] * wide, SHOT[1] * -(-len(shots) // wide)))
    pen, font = ImageDraw.Draw(sheet), load_note_font(16)
    for number, (moment, image) in enumerate(shots):
        corner = (number % wide * SHOT[0], number // wide * SHOT[1])
        sheet.paste(image, corner)
        if len(shots) > 1:
            # A dark edge keeps the time readable on every picture.
            pen.text((corner[0] + 8, corner[1] + SHOT[1] - 26), _length(moment), fill="white", font=font, stroke_width=2, stroke_fill="black")
    sheet.save(picture)
