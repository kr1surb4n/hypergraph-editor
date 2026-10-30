# NEXT_STEPS.md — Active Queue

Only the immediate work. Completed items move to `PROJECT_STATE.md`.

## Now

1. Confirm the materialization rule in design §10.8.
2. Ask for approval of the design doc.
3. Invoke `writing-plans` and write the implementation plan.

## Next (after the gate)

6. Phase 1 — model module + failing tests, no UI.
7. Phase 1 — a path in, a canvas document out: files and folders as nodes, one collapsed group per subfolder.
8. Phase 1 — expand a folder node into its child canvas, in the parent's coordinates; collapse back.
9. Phase 2 — smallest canvas that draws one node and one arrow (DearPyGUI 2.3.1 in a venv).

## Blocked / waiting on the user

- Storage approach: folder files + one owning process, SQLite WAL, or append-only log.
- What "config-free resolutions" means.
