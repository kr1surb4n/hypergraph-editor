# workspace_shell_dpg

Minimal DearPyGUI drawlist-based infinite canvas shell. No legacy editor widgets.

## Manual launch
From the library/worktree with DearPyGUI available:

```bash
cd hypergraph-easy-library && ../.venv/bin/python -m workspace_shell_dpg
```

Smoke checklist (requires a display): launch, see folder/file cards and virtual notes, pan/zoom, select, drag moves card (dispatches view-local `move_placement` via `workspace_core.Dispatcher`), drag bottom-right handle to resize (dispatches `resize_placement`, min 120×80), right-click card for Represent as…/Inspect/Edit note (notes), on a file/folder card choose **Represent as → Preview** (read-only, MIME-aware text/folder/non-text/unreadable fallback, 16 KB or 200 lines with `… (truncated)` when cut; reflows on resize), right-click empty canvas for Add note → edit popup (Save dispatches `set_note_text`), durable note/text/size/move/representation persisted to `.canvas/shell_canvas.json` (preview content is never persisted). Manual DPG UI smoke may be environment-limited.

## Handoff notes
- **Representations/rendering:** cards render via representation-aware drawlist logic (virtual notes show wrapped/clipped note text using Pillow layout and effective size; **Preview** cards show read-only MIME-aware content/fallback lines via `workspace_shell_dpg.preview` with a render cache keyed by `(path, mtime_ns, size, 16384, 200)`; other file cards show label/path). Registry/menu contracts and command dispatch live in `workspace_core`/`workspace_shell_dpg`.
- **Portal hooks:** no portal/projection rendering yet. Future work should render portal frames as scene objects and render contents through the same camera/renderer pipeline against projected view models, reusing command/policy checks.
- **Command/state:** committed view-local mutations dispatch through `workspace_core.Dispatcher` into shell `SceneState`; history records successful reversible commands (undo execution still out of scope). Filesystem remains read-only (no file edits; preview content is not persisted).
