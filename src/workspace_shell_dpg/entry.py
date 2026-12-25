"""Works out which folder the shell should open. No display needed, so it is easy to test."""

import os
from pathlib import Path


# Read PROJECT_FOLDER out of a .env file, or give back None when it is not there.
def _dotenv_folder(cwd: Path) -> str | None:
    # A missing key falls through to cwd, so an unreadable file must not crash the run.
    try:
        text = (cwd / ".env").read_text()
    except (FileNotFoundError, OSError, UnicodeDecodeError):
        return None
    # Go through the lines and take the first one that sets PROJECT_FOLDER.
    for line in text.splitlines():
        # Strip the outer whitespace before judging the line.
        stripped = line.strip()
        # Skip blank lines and comments, they carry no value.
        if not stripped or stripped.startswith("#"):
            continue
        # Split on the first = so values that contain = stay whole.
        key, sep, value = stripped.partition("=")
        if not sep or key.strip() != "PROJECT_FOLDER":
            continue
        # Keep the raw value for the quote-stripping step.
        value = value.strip()
        # Strip one matching pair of quotes around the value, if present.
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        return value
    # The file never mentioned the key, so let the caller fall through.
    return None


# Resolve the canvas folder: CLI argument, then env, then .env, then cwd.
def resolve_folder(cli_arg: str | None, env: dict, cwd: Path) -> Path:
    # The CLI argument wins over everything.
    if cli_arg:
        return Path(cli_arg)
    # PROJECT_FOLDER in the environment is second.
    if env.get("PROJECT_FOLDER"):
        return Path(env["PROJECT_FOLDER"])
    # A .env file in cwd is third.
    dotenv = _dotenv_folder(cwd)
    if dotenv:
        return Path(dotenv)
    # With nothing given, the working directory is the canvas.
    return cwd
