# workspace_shell_dpg

Minimal DearPyGUI drawlist-based infinite canvas shell. No legacy editor widgets.

## Manual launch
From the library/worktree with DearPyGUI available:

```bash
cd hypergraph-easy-library && ../.venv/bin/python -m workspace_shell_dpg
```

Smoke checklist (requires a display): launch, see folder/file cards and virtual notes, pan/zoom, select, drag moves card (dispatches view-local `move_placement` via `workspace_core.Dispatcher`), drag bottom-right handle to resize (dispatches `resize_placement`, min 120×80), right-click card for Represent as…/Inspect/Edit note (notes), right-click empty canvas for Add note → edit popup (Save dispatches `set_note_text`), durable note/text/size/move persisted to `.canvas/shell_canvas.json`. Manual DPG UI smoke may be environment-limited.

## Handoff notes
- **Representations/rendering:** cards render via representation-aware drawlist logic (virtual notes show wrapped/clipped note text using Pillow layout and effective size; file cards show label/path). Registry/menu contracts and command dispatch live in `workspace_core`/`workspace_shell_dpg`.
- **Portal hooks:** no portal/projection rendering yet. Future work should render portal frames as scene objects and render contents through the same camera/renderer pipeline against projected view models, reusing command/policy checks.
- **Command/state:** committed view-local mutations dispatch through `workspace_core.Dispatcher` into shell `SceneState`; history records successful reversible commands (undo execution still out of scope). Text preview for files is a future slice (read-only).
