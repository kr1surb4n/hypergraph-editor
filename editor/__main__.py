"""Task 8: `python -m editor` — resolve a folder and open it as a canvas."""

import os
import sys
from pathlib import Path

from editor.entry import resolve_folder


# Print a one-line usage and stop, without touching DearPyGUI at all.
def _print_usage() -> int:
    print("usage: python -m editor [FOLDER] [--headless --frames N] — open FOLDER (or cwd) as a canvas")
    return 0


# Run the editor: resolve the folder, then open the DearPyGUI window.
def main() -> int:
    # Parse simple flags.
    headless = "--headless" in sys.argv
    frames = 0
    if "--frames" in sys.argv:
        try:
            idx = sys.argv.index("--frames")
            frames = int(sys.argv[idx + 1])
        except (IndexError, ValueError):
            frames = 0

    # --help is answered before any display library is imported.
    if len(sys.argv) > 1 and sys.argv[1] in ("--help", "-h"):
        return _print_usage()

    # DearPyGUI 2.3.1 cannot render without a viewport: render_dearpygui_frame
    # segfaults with no viewport (reproduced 2026-11-08), so --headless
    # reports the unsupported renderer and exits 1 instead of crashing.
    if headless:
        print(
            "error: --headless is not supported by DearPyGUI 2.3.1 "
            "(render_dearpygui_frame segfaults without a viewport); "
            "run the editor normally instead",
            file=sys.stderr,
        )
        return 1

    # Import DearPyGUI here, so --help and the tests stay display-free.
    import dearpygui.dearpygui as dpg

    from editor.window import open_canvas

    # Resolve the canvas folder: CLI argument, then env, then .env, then cwd.
    # Filter out our flags for resolve_folder.
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    folder = resolve_folder(
        args[0] if args else None,
        os.environ,
        Path.cwd(),
    )
    # Create the context before any other DearPyGUI call, then open the window.
    dpg.create_context()
    try:
        open_canvas(folder)
        if headless:
            dpg.setup_dearpygui()
            # Render N frames without a viewport (headless smoke test).
            for _ in range(max(1, frames)):
                dpg.render_dearpygui_frame()
        else:
            dpg.create_viewport(title="Hypergraph Editor")
            dpg.setup_dearpygui()
            dpg.show_viewport()
            # Hand control to DearPyGUI until the window closes.
            dpg.start_dearpygui()
    finally:
        # Free the context even when startup or the event loop raises.
        dpg.destroy_context()
    return 0


# Run main only when this module is executed, not when it is imported.
if __name__ == "__main__":
    sys.exit(main())
