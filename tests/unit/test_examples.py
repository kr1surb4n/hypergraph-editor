"""The examples and the tutorial do what they say."""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from hypergraph_library import Hypergraph

ROOT = Path(__file__).parents[2]
EXAMPLES = ROOT / "examples"
ENVIRONMENT = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "HYPERGRAPH": str(ROOT / "src/hypergraph_library/bin/hypergraph"), "HYPERGRAPH_PYTHON": sys.executable}


# Run an example in a folder and give what it says.
def run(folder, *command):
    done = subprocess.run([str(one) for one in command], cwd=folder, env=ENVIRONMENT, capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return done.stdout


# Tasks wait for each other, until what they wait for is done.
def test_todo(tmp_path):
    todo = (sys.executable, EXAMPLES / "todo.py")
    assert run(tmp_path, *todo) == "Next: nothing, all is done\n"
    assert run(tmp_path, *todo, "add", "Paint", "Buy paint", "Move the shelf") == "Next: Buy paint, Move the shelf\n"
    assert run(tmp_path, *todo, "done", "Buy paint") == "Next: Move the shelf\n"
    assert run(tmp_path, *todo, "done", "Move the shelf") == "Next: Paint\n"
    assert "Paint — waits for → Buy paint" in run(tmp_path, *todo, "all")
    wrong = subprocess.run([*map(str, todo), "done", " "], cwd=tmp_path, env=ENVIRONMENT, capture_output=True, text=True)
    assert wrong.returncode == 1 and wrong.stderr.startswith("That does not work:")


# The watcher tells what is there and what comes.
def test_watcher(tmp_path):
    graph = Hypergraph(tmp_path)
    first = graph.join("a", "x", "b")
    running = subprocess.Popen([sys.executable, str(EXAMPLES / "watcher.py"), str(tmp_path)], env=ENVIRONMENT, stdout=subprocess.PIPE, text=True)
    try:
        assert running.stdout.readline() == "+ a — x → b\n"
        graph.take_out(first)
        assert running.stdout.readline() == "- a — x → b\n"
    finally:
        running.kill()
        running.communicate()


# The same library from JavaScript.
@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")
def test_cookbook(tmp_path):
    assert run(tmp_path, "node", EXAMPLES / "cookbook.mjs").splitlines()[0] == "Pancakes: eggs, flour, milk"
    said = run(tmp_path, "node", EXAMPLES / "cookbook.mjs", "eggs", "flour", "milk")
    assert "Pancakes: you can cook it now" in said and "Bread: still needs water, yeast" in said
    assert len(Hypergraph(tmp_path).find(word="needs")) == 3
    # A question that cannot be answered, and a command that is not there, are errors and no endless waiting.
    code = f"import {{ open }} from '{EXAMPLES / 'hypergraph.mjs'}'; const l = open('.'); await l.join('a', 'x').catch((e) => console.log(e.message)); l.close(); await open('.', {{ command: '/no/such' }}).things().catch((e) => console.log(e.code));"
    assert run(tmp_path, "node", "--input-type=module", "-e", code).splitlines() == ["A relation needs a thing, a word and at least one more thing", "ENOENT"]


# And from the shell.
def test_shell(tmp_path):
    run(tmp_path, sys.executable, EXAMPLES / "todo.py", "add", "Paint the wall", "Buy paint")
    assert run(tmp_path, EXAMPLES / "who_waits.sh").splitlines() == ["Paint the wall — waits for → Buy paint", "Paint the wall — waits for → dry weather"]


# Every program in the tutorial runs, one after the other, and says what the tutorial says.
def test_tutorial(tmp_path):
    text = (ROOT / "docs/tutorials/build-your-own-application.md").read_text()
    parts = re.findall(r"```python\n(.*?)```.*?```text\n(.*?)```", text, re.S)
    assert len(parts) == 3
    for code, said in parts:
        (tmp_path / "step.py").write_text(code)
        assert run(tmp_path, sys.executable, "step.py") == said
