#!/usr/bin/env bash
# tasks.sh — small helpers for the workspace.
#
# Usage:
#   ./tasks.sh venv          # create .venv and install the project
#   ./tasks.sh run [FOLDER]  # open a folder as a canvas
#   ./tasks.sh demo [--fresh]  # build the demo project once and open it; --fresh builds it anew
#   ./tasks.sh hypergraph …  # the library as a command, for example: hypergraph find
#   ./tasks.sh test          # run every test (unit + gui)
#   ./tasks.sh test-unit     # run the fast tests that need no window
#   ./tasks.sh test-gui      # drive the real window on a private virtual screen
#   ./tasks.sh test-archive  # run the first attempt's own tests
#   ./tasks.sh tour          # take fresh pictures of the window for the docs

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$HERE/.venv"
OLD="$HERE/archive/first-attempt/hypergraph-easy-library"

# Create the venv and install the project when it is not there yet, or when one of its commands is missing.
setup_venv() {
    if [ ! -x "$VENV/bin/pytest" ]; then
        python3 -m venv "$VENV"
        "$VENV/bin/pip" -q install -e "$HERE[dev,analysis]"
    elif [ ! -x "$VENV/bin/hypergraph" ]; then
        # An environment from before the command existed does not get it by itself.
        "$VENV/bin/pip" -q install --no-deps -e "$HERE"
    fi
}

# Run pytest from the project root with the given options.
run_tests() {
    setup_venv
    cd "$HERE"
    "$VENV/bin/pytest" -q "$@"
}

# Build the demo project when it is not there, and open it. The old one is never deleted, only moved aside.
open_demo() {
    setup_venv
    if [ "${1:-}" = "--fresh" ] && [ -e "$HERE/demo" ]; then
        local old
        old="$HERE/demo-old-$(date +%Y-%m-%d_%H-%M-%S)"
        mv "$HERE/demo" "$old"
        echo "The old demo is in $old"
    fi
    [ -e "$HERE/demo" ] || "$VENV/bin/python" "$HERE/examples/build_demo.py" "$HERE/demo"
    exec "$VENV/bin/python" -m workspace_shell_dpg "$HERE/demo"
}

# Make a package of the library alone, without the editor, in dist/.
build_library() {
    setup_venv
    local work
    work="$(mktemp -d)"
    # It is put together outside of the project, so that nothing is left over here.
    cp "$HERE/library/pyproject.toml" "$HERE/LICENSE" "$HERE/src/hypergraph_library/README.md" "$work/"
    cp -r "$HERE/src/hypergraph_library" "$work/"
    find "$work" \( -name __pycache__ -o -name .canvas \) -prune -exec rm -r {} +
    "$VENV/bin/pip" -q wheel --no-deps --wheel-dir "$HERE/dist" "$work"
    rm -r "$work"
    ls "$HERE/dist"/hypergraph_library-*.whl
}

# Run all tests with a mark in so many independent groups side by side. No test shares a folder or a screen with another.
run_in_groups() {
    setup_venv
    cd "$HERE"
    local logs status=0 pids=()
    logs="$(mktemp -d)"
    # Collect the test names once and deal them out like cards.
    "$VENV/bin/pytest" -q -m "$1" --collect-only | grep '::' > "$logs/all"
    # Without a single test something is wrong.
    [ -s "$logs/all" ] || { echo "no tests were found" >&2; rm -r "$logs"; return 1; }
    split -n "r/$2" "$logs/all" "$logs/group."
    for group in "$logs"/group.*; do
        [ -s "$group" ] || continue
        xargs -d '\n' "$VENV/bin/pytest" -q -p no:cacheprovider < "$group" > "$group.log" 2>&1 &
        pids+=("$!")
    done
    for pid in "${pids[@]}"; do wait "$pid" || status=1; done
    cat "$logs"/*.log
    rm -r "$logs"
    return "$status"
}

# Run the window tests, each group on its own screens.
run_gui_tests() {
    run_in_groups gui 18
}

# Run the quick tests and the window tests at the same time; fail when either fails.
run_all_tests() {
    setup_venv
    local status=0
    run_gui_tests & local gui=$!
    run_in_groups "not gui" 2 || status=1
    wait "$gui" || status=1
    return "$status"
}

case "${1:-}" in
    venv)         setup_venv ;;
    run)          setup_venv; shift; exec "$VENV/bin/python" -m workspace_shell_dpg "$@" ;;
    demo)         open_demo "${2:-}" ;;
    hypergraph)   setup_venv; shift; exec "$VENV/bin/hypergraph" "$@" ;;
    test)         run_all_tests ;;
    test-unit)    run_tests -m "not gui" ;;
    test-gui)     run_gui_tests ;;
    library)      build_library ;;
    # Take fresh pictures of the real window for the documents.
    tour)         setup_venv; exec "$VENV/bin/python" "$HERE/tests/gui/tour.py" "$HERE/docs/pictures" ;;
    # The old code is not installed, so its own pytest settings find it.
    test-archive) setup_venv; cd "$OLD"; "$VENV/bin/pytest" -q tests ;;
    *) echo "usage: $0 {venv|run [FOLDER]|demo [--fresh]|hypergraph …|test|test-unit|test-gui|test-archive|tour|library}" >&2; exit 2 ;;
esac
