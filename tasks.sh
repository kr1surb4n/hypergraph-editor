#!/usr/bin/env bash
# tasks.sh — small helpers for the Hypergraph Workbench.
#
# Usage:
#   ./tasks.sh venv             # create the .venv and install the library + pytest + dearpygui
#   ./tasks.sh test             # run the whole test suite (unit + acceptance + gui)
#   ./tasks.sh test-unit        # run only tests not marked acceptance
#   ./tasks.sh test-acceptance  # run only tests marked acceptance
#   ./tasks.sh demo             # run the small folder-to-canvas demo
#   ./tasks.sh all              # test + demo in sequence

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$HERE/.venv"
LIB="$HERE/hypergraph-easy-library"

# Create the venv and install the editable library, pytest and dearpygui if pytest is missing.
setup_venv() {
    if [ ! -x "$VENV/bin/pytest" ]; then
        python3 -m venv "$VENV"
        "$VENV/bin/pip" -q install -e "$LIB[dev]" "dearpygui==2.3.1"
    fi
}

# Run the whole test suite on the current branch.
test_m1() {
    setup_venv
    cd "$HERE"
    "$VENV/bin/pytest" "$LIB/tests" -q
}

# Run only the tests that are not marked acceptance.
test_unit() {
    setup_venv
    cd "$HERE"
    "$VENV/bin/pytest" "$LIB/tests" -q -m "not acceptance"
}

# Run the weak tier; tolerate "nothing collected" only while no test is marked acceptance yet.
test_acceptance() {
    setup_venv
    cd "$HERE"
    rc=0
    "$VENV/bin/pytest" "$LIB/tests" -q -m acceptance || rc=$?
    if [ "$rc" -eq 5 ] && ! grep -rqs "mark\.acceptance" "$LIB/tests"; then
        echo "no acceptance tests collected yet (exit 5)"
        return 0
    fi
    return "$rc"
}

# Run the small folder-to-canvas demo.
demo() {
    setup_venv
    PYTHONPATH="$LIB/src" "$VENV/bin/python" "$HERE/demo.py"
}

case "${1:-}" in
    test) test_m1 ;;
    test-unit) test_unit ;;
    test-acceptance) test_acceptance ;;
    venv)  setup_venv ;;
    demo)  demo ;;
    all) test_m1 && demo ;;
    *) echo "usage: $0 {test|test-unit|test-acceptance|venv|demo|all}" >&2; exit 2 ;;
esac