"""Run a manual smoke test for the drawlist-based infinite canvas shell.

Manual smoke checklist (requires a display; no headless DPG render test):
- Launch: `cd hypergraph-easy-library && ../.venv/bin/python -m workspace_shell_dpg`
- See cards rendered on a drawlist canvas (no node_editor widgets).
- Pan: drag on empty canvas to move the view.
- Zoom: use mouse wheel to zoom in/out.
- Select: left-click a card to select it (highlighted).
- Drag: left-drag a selected/hit card to move it.
- Commit: releasing a drag dispatches a view-local move command through Dispatcher;
  the card's position persists in session state.
- Right-click: shows a minimal placeholder menu.
"""

from workspace_shell_dpg.adapter_dpg import main


# Run the canvas shell when this module is executed as a script.
if __name__ == "__main__":
    raise SystemExit(main())
