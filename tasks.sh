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
#   ./tasks.sh sync-init        # create the shared bare repo (once)
#   ./tasks.sh sync-add        # add the remote and fetch
#   ./tasks.sh sync-up         # push local branch to remote
#   ./tasks.sh sync-down       # fetch remote and merge if fast-forward
#   ./tasks.sh sync            # alias for sync-up
#   ./tasks.sh pull-sync       # alias for sync-down
#   ./tasks.sh sync-tree      # show branches and where they point on remote
#   ./tasks.sh sync-keep      # keep the current worktree; warn about duplicates
#   ./tasks.sh sync-replace   # drop any linked worktree before using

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

# Sync hub — shared bare repo for cross-copy work (user + agent).
SYNC="$HOME/00___Castle/07__WorkShops/hypergraph-sync.git"

# Create the bare repo if it does not exist (run once).
sync_init() {
    if [[ ! -d "$SYNC" ]]; then
        git init --bare "$SYNC"
        echo "bare repo created at $SYNC"
    else
        echo "bare repo already at $SYNC"
    fi
}

# Add / refresh the remote in this repo.
sync_add() {
    cd "$HERE"
    if git remote get-url sync >/dev/null 2>&1; then
        git remote set-url sync "$SYNC"
    else
        git remote add sync "$SYNC"
    fi
    git fetch sync || true
    echo "remote 'sync' -> $SYNC"
}

# Push the current branch to the remote.
sync_up() {
    cd "$HERE"
    local branch
    branch=$(git rev-parse --abbrev-ref HEAD)
    git push sync "$branch" || echo "push failed (is branch committed?)"
}

# Fetch from remote; merge only if the remote is ahead of HEAD and fast-forward.
sync_down() {
    cd "$HERE"
    sync_add
    git fetch sync
    local branch
    branch=$(git rev-parse --abbrev-ref HEAD)
    if ! git rev-parse --verify --quiet "sync/$branch"; then
        echo "no remote branch sync/$branch yet"
        return 0
    fi
    if git merge-base --is-ancestor HEAD "sync/$branch"; then
        # The remote is ahead; merge only if it is a fast-forward.
        git merge --ff-only "sync/$branch" || {
            echo "not fast-forward; resolve manually (e.g. git merge sync/$branch)"
            return 1
        }
    elif git merge-base --is-ancestor "sync/$branch" HEAD; then
        echo "already up to date with sync/$branch"
    else
        echo "HEAD and sync/$branch have diverged; merge manually"
    fi
}

# Show remote branches and where HEAD / the branch point.
sync_tree() {
    cd "$HERE"
    local branch
    branch=$(git rev-parse --abbrev-ref HEAD)
    echo "=== local branch ==="
    git branch -vv
    echo "=== remote (sync) ==="
    git branch -r | grep sync/ || echo "no sync branches fetched"
    echo "=== current branch points ==="
    echo "HEAD: $(git rev-parse --short HEAD) $(git log -1 --pretty=%s)"
    if git rev-parse --verify --quiet "sync/$branch"; then
        echo "sync/$branch: $(git rev-parse --short "sync/$branch") $(git log -1 --pretty=%s "sync/$branch")"
    else
        echo "sync/$branch: none fetched"
    fi
}

# Keep the worktree; do not delete it (our agreement: the user's copy stays).
sync_keep() {
    echo "worktree preserved at $(pwd) — branch $(git rev-parse --abbrev-ref HEAD) at $(git rev-parse --short HEAD)"
    echo "for the other copy: copy -a this folder, then git checkout <branch>"
}

# Before replacing, warn if there is a second worktree linked to this repo.
sync_replace() {
    echo "WARNING: if a linked worktree exists for this repo, removing this one does not delete the branch."
    echo "use sync-keep to preserve instead."
}

case "${1:-}" in
    test) test_m1 ;;
    test-unit) test_unit ;;
    test-acceptance) test_acceptance ;;
    venv)  setup_venv ;;
    demo)  demo ;;
    all)   test_m1 && demo ;;
    sync-init)   sync_init ;;
    sync-add)    sync_add ;;
    sync-up)     sync_up ;;
    sync)        sync_up ;;
    sync-down)   sync_down ;;
    pull-sync)   sync_down ;;
    sync-tree)   sync_tree ;;
    sync-keep)   sync_keep ;;
    sync-replace) sync_replace ;;
    *) echo "usage: $0 {test|test-unit|test-acceptance|venv|demo|all|sync-init|sync-add|sync-up|sync|sync-down|pull-sync|sync-tree|sync-keep|sync-replace}" >&2; exit 2 ;;
esac