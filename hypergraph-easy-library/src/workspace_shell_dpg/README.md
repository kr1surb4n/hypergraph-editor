# workspace_shell_dpg

Minimal DearPyGUI drawlist-based infinite canvas shell (Plan 2, Slice A). No legacy editor widgets.

## Manual launch
From the library/worktree with DearPyGUI available:

```bash
cd hypergraph-easy-library && ../.venv/bin/python -m workspace_shell_dpg
```

Smoke checklist: launch, see cards, pan/zoom, select, drag moves card (dispatches view-local `move_placement` via `workspace_core.Dispatcher`), right-click placeholder menu. Requires a display.

## Handoff notes for Plan 3+
- **Representations:** cards currently render as simple rectangles/labels. Plan 3 should introduce representation registry/contracts and let the adapter render/select/edit via representation-provided view/action hooks (right-click "Represent as..." placeholder is the entry point).
- **Portal hooks:** no portal/projection rendering yet. Future work should render portal frames as scene objects and render contents through the same camera/renderer pipeline against projected view models, reusing command/policy checks.
- **Command/state:** committed moves dispatch through `workspace_core.Dispatcher` into a shell-local scene state; richer core-backed placement state and history/undo execution can be wired as Plan 1/2 seams evolve.
