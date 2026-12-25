# First attempt (archived)

The first editor, built on DearPyGUI's `node_editor`, and its library `hypergraph_easy`.
It is kept for reference. Nothing in `src/` imports it.

- `editor/` — the node-editor window.
- `hypergraph-easy-library/` — model, sidecar store, identity repair, field-by-field merge.
- `docs/`, `work_logs/` — plans, reviews and logs up to 2026-11-08.

Why it was left: the node editor fought the infinite canvas, changes had no single path,
and there was no undo. See `docs/design/foundation/00-overview.md`.

Ideas still worth taking from here later: `merge.py` (merging edits from two programs)
and `identity.py` (following a file after a rename).

Run its tests from the project root: `./tasks.sh test-archive`
