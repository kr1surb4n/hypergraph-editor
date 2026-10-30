#!/usr/bin/env bash
# tasks.sh — small helpers for the Hypergraph Workbench.
#
# Usage:
#   ./tasks.sh test      # run the M1 model tests on the current branch
#   ./tasks.sh venv     # create the .venv and install pytest
#   ./tasks.sh demo     # run the small folder-to-canvas demo
#   ./tasks.sh all      # test + demo in sequence

set -euo pipefail

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$HERE/.venv"
LIB="$HERE/hypergraph-easy-library"

# Create the venv and install pytest if it is not already there.
setup_venv() {
    if [ ! -x "$VENV/bin/pytest" ]; then
        python3 -m venv "$VENV"
        "$VENV/bin/pip" -q install pytest
    fi
}

# Run the M1 model tests on the current branch.
test_m1() {
    setup_venv
    cd "$HERE"
    "$VENV/bin/pytest" "$LIB/tests" -q
}

# Run the small folder-to-canvas demo.
demo() {
    setup_venv
    PYTHONPATH="$LIB/src" "$VENV/bin/python" "$HERE/demo.py"
}

case "${1:-}" in
    test) test_m1 ;;
    venv)  setup_venv ;;
    demo)  demo ;;
    all) test_m1 && demo ;;
    *) echo "usage: $0 {test|venv|demo|all}" >&2; exit 2 ;;
esac