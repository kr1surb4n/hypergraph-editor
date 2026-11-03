"""Headless GUI smoke test: editor initializes and runs without crashing.

Tests the editor's CLI entry point runs without immediate crash."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest


def _run_editor_with_timeout(folder: Path, timeout: int = 5) -> subprocess.CompletedProcess | None:
    """Run the editor with a timeout.
    
    Returns CompletedProcess if it exits within timeout, None if it times out
    (which is expected - the editor runs until the window is closed).
    """
    env = os.environ.copy()
    env["PYTHONPATH"] = str(Path(__file__).parents[2] / "hypergraph-easy-library" / "src")

    cmd = [
        sys.executable,
        "-m",
        "editor",
        str(folder),
    ]

    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired as e:
        # Timeout is expected - the editor runs until closed
        return None


@pytest.mark.smoke
def test_editor_cli_starts_and_runs(tmp_path):
    """Editor CLI starts, runs for a few seconds, exits cleanly on timeout."""
    # Create a minimal folder structure
    test_folder = tmp_path / "smoke_test"
    test_folder.mkdir()
    (test_folder / "file.txt").write_text("hello")

    # Run editor with timeout (expected to time out = success)
    result = _run_editor_with_timeout(test_folder, timeout=5)

    # Should either exit cleanly (0) or timeout (None), not crash
    if result is not None:
        assert result.returncode == 0, (
            f"Editor crashed with code {result.returncode}\n"
            f"stdout:\n{result.stdout}\n"
            f"stderr:\n{result.stderr}"
        )
        # No traceback in stderr
        assert "Traceback" not in result.stderr, f"Traceback in stderr:\n{result.stderr}"
    # If None (timeout), that's also success - editor ran without crashing


@pytest.mark.smoke
def test_editor_loads_fixture_runs(tmp_path):
    """Editor loads the fixture folder and runs without immediate crash."""
    # Copy fixture to temp
    fixture_src = Path(__file__).parents[2] / "hypergraph-easy-library" / "tests" / "fixture_folder"
    test_folder = tmp_path / "fixture_copy"
    import shutil

    shutil.copytree(fixture_src, test_folder)

    # Run editor with timeout
    result = _run_editor_with_timeout(test_folder, timeout=5)

    # Should either exit cleanly (0) or timeout (None), not crash
    if result is not None:
        assert result.returncode == 0, (
            f"Editor crashed with code {result.returncode}\n"
            f"stdout:\n{result.stdout}\n"
            f"stderr:\n{result.stderr}"
        )
        # No traceback
        assert "Traceback" not in result.stderr, f"Traceback in stderr:\n{result.stderr}"
    # If None (timeout), that's also success


@pytest.mark.smoke
def test_editor_help_exits_cleanly():
    """Editor --help exits cleanly without initializing DearPyGUI."""
    env = os.environ.copy()
    env["PYTHONPATH"] = str(Path(__file__).parents[2] / "hypergraph-easy-library" / "src")

    cmd = [sys.executable, "-m", "editor", "--help"]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=5, env=env)

    # Should exit cleanly
    assert result.returncode == 0, (
        f"Editor --help exited with code {result.returncode}\n"
        f"stdout:\n{result.stdout}\n"
        f"stderr:\n{result.stderr}"
    )

    # Should print usage
    assert "usage:" in result.stdout.lower()
    assert "editor" in result.stdout.lower()