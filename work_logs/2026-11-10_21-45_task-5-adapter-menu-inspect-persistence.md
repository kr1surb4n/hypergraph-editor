# Work Log — 2026-11-10 — Task 5: DPG adapter menu, Inspect, and persistence wiring

## Task
Wire the Task 3 menu model, Task 4 persistence, and the Task 2 command seam into the DPG adapter shell:
right-click menu from the pure model, Inspect as read-only info, load persisted canvas on startup, save
after committed durable changes.

## Change this round
- `workspace_shell_dpg/adapter_dpg.py`:
  - `main(cli_arg=None)` resolves the canvas folder via `editor.entry.resolve_folder` and loads the
    session scene through the new `initial_scene(folder)` (demo scene + persisted durable overlay,
    persisted wins by placement id).
  - Builds the `RepresentationRegistry` once per session via `default_registry()`.
  - Right-click (mouse button 2) hit-tests and opens a popup menu rendered from
    `build_context_menu`; “Represent as...” submenu entries and current-representation actions run via
    `run_action` → `dispatcher.dispatch`, persist via `save_shell_canvas` and redraw on success.
  - Inspect (`inspect` command) is handled directly in the adapter as a read-only info popup.
  - Drag commit now persists when `CommandResult.ok`.
- `workspace_shell_dpg/__main__.py`: passes CLI arg through; puts repo root on sys.path so
  `editor.entry` resolves when launched via `python -m workspace_shell_dpg` from the library folder.

## TDD
- Task 5 added no new pure tests (adapter/DPG wiring; brief: existing shell unit tests remain green, no mandatory headless DPG GUI test).
- Focused: 47 passed; full `./tasks.sh test` → 211 passed.

## Verification
- Focused pure tests (Task 5 list) → 47 passed.
- Full suite → 211 passed.
- Manual smoke: `cd hypergraph-easy-library && ../.venv/bin/python -m workspace_shell_dpg` launched and ran the DPG loop (stopped by timeout; exit 124); run with persisted folder via CLI arg also launched clean. GUI interaction (menu open, switch, inspect, restart-persist) is manual/headless-limited.

## Next
- Task 6: tutorial doc for extending representations.
- Task 7: verification/exports/handoff.
