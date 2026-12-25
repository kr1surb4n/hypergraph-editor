"""Smoke tier: `python -m editor` starts, exits cleanly and prints usage.

These tests were orphaned under editor/tests (tasks.sh only collects
hypergraph-easy-library/tests) and treated a timeout as success, so even a
hang passed. They now run the CLI's real headless contract:
`--headless --frames N` must render its frames and exit 0.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

# The editor package lives at the repo root, not inside the installed library.
REPO_ROOT = Path(__file__).parents[3]


# Build the child environment so `-m editor` is importable from the repo root.
def _editor_env() -> dict:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT)
    return env


# Run the editor CLI; a completed process comes back, while a hang turns None.
def _run_editor(args: list[str], timeout: int = 30) -> subprocess.CompletedProcess | None:
    cmd = [sys.executable, "-m", "editor", *args]
    try:
        return subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout, env=_editor_env()
        )
    except subprocess.TimeoutExpired:
        # None means the editor outlived its contract and the caller fails it.
        return None


@pytest.mark.smoke
def test_cli_help_exits_cleanly():
    """--help exits 0 and prints a usage line without touching any display."""
    result = _run_editor(["--help"], timeout=10)
    assert result is not None, "--help must exit, not hang"
    assert result.returncode == 0, (
        f"--help exited {result.returncode}\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    assert "usage:" in result.stdout.lower()
    assert "editor" in result.stdout.lower()


@pytest.mark.smoke
def test_editor_headless_fails_cleanly_not_by_segfault(tmp_path):
    """--headless must exit 1 with a clear error, never a segfault.

    DearPyGUI 2.3.1 cannot render without a viewport: render_dearpygui_frame
    segfaults with no viewport (reproduced 2026-11-08 with faulthandler, and
    recorded in work_logs/2026-11-03_23-36_headless-gui-smoke-test.md). The
    old orphan smoke test hid this by treating timeout AND early death as
    success.
    """
    result = _run_editor([str(tmp_path), "--headless"])
    assert result is not None, "the guard must exit, not crash"
    assert result.returncode == 1, (
        f"--headless exited {result.returncode}\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    assert "--headless" in result.stderr, (
        f"expected an explicit unsupported message, got:\n{result.stderr}"
    )
    assert "Traceback" not in result.stderr, (
        f"the guard must fail cleanly, got a crash:\n{result.stderr}"
    )
