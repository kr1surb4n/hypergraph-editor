"""Run a manual smoke test for the drawlist-based infinite canvas shell.

Manual smoke checklist (requires a display; no headless DPG render test):
- Launch: `cd hypergraph-easy-library && ../.venv/bin/python -m workspace_shell_dpg`
- See cards rendered on a drawlist canvas (no legacy editor widgets).
- Pan: drag on empty canvas to move the view.
- Zoom: use mouse wheel to zoom in/out.
- Select: left-click a card to select it (highlighted).
- Drag: left-drag a selected/hit card to move it.
- Commit: releasing a drag dispatches a view-local move command through Dispatcher;
  the card's position persists in session state and is saved to the canvas sidecar.
- Right-click: shows the model-driven context menu (Represent as..., Inspect).
- Inspect: shows a read-only info popup with the card fields.
- Startup: loads the persisted durable shell canvas from the chosen folder.
"""

import sys
from pathlib import Path

# Make the repository root importable so the editor entry module can be found
# when this shell is launched from the library folder.
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from workspace_shell_dpg.adapter_dpg import main


# Run the canvas shell when this module is executed as a script.
if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else None))
