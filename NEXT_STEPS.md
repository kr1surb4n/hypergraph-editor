# NEXT_STEPS.md — Active Queue

Only the immediate work. Completed items move to `PROJECT_STATE.md`.

## Now

1. User vetoes or accepts the `.canvas/` sidecar idea.
2. Write the design doc in `docs/superpowers/specs/2026-10-30-hypergraph-workbench-design.md`.
3. Builder check on the design doc (fresh subagent).
4. Resolve the "theirs" pile with the user, then request approval.
5. Invoke `writing-plans` and write the implementation plan.

## Next (after the gate)

6. Phase 1 — model module + failing tests, no UI.
7. Phase 1 — a path in, a canvas document out: files and folders as nodes, one collapsed group per subfolder.
8. Phase 1 — expand a folder node into its child canvas, in the parent's coordinates; collapse back.
9. Phase 2 — smallest canvas that draws one node and one arrow (DearPyGUI 2.3.1 in a venv).

## Blocked / waiting on the user

- Storage approach: folder files + one owning process, SQLite WAL, or append-only log.
- What "config-free resolutions" means.
