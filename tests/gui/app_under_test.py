"""Starts the real shell and answers questions about its widgets on stdin/stdout.

Only the tests use this. The shell itself knows nothing about it, so production
code stays free of test hooks.
"""

import json
import sys
import threading

import dearpygui.dearpygui as dpg

from workspace_shell_dpg.adapter_dpg import main


# List every visible widget that has a label or a value, with its place on the window.
def _visible_widgets() -> list[dict]:
    found = []
    for item in dpg.get_all_items():
        try:
            if not dpg.is_item_visible(item):
                continue
            state = dpg.get_item_state(item)
            kind = dpg.get_item_type(item).split("::")[-1]
            # Text widgets carry their words in the value, not in the label.
            text = dpg.get_value(item) if kind in ("mvText", "mvInputText") else dpg.get_item_label(item)
            found.append(
                {
                    "text": str(text or ""),
                    "alias": dpg.get_item_alias(item) or "",
                    "kind": kind,
                    "min": state.get("rect_min") or state.get("pos"),
                    "size": state.get("rect_size") or [0, 0],
                    # An input is active once the keyboard writes into it.
                    "active": bool(state.get("active", False)),
                    "enabled": bool(dpg.get_item_configuration(item).get("enabled", True)),
                }
            )
        except Exception:
            # A widget can vanish between listing and asking; skip it.
            continue
    return found


# Is set once the window is there. Asking for widgets earlier crashes the whole program.
_ready = threading.Event()
_show_viewport = dpg.show_viewport


# Show the window as always, and then let questions through.
def _show_and_tell(*args, **settings) -> None:
    _show_viewport(*args, **settings)
    _ready.set()


# Answer one JSON line for every line the test sends: how many frames were drawn, or the widgets.
def _serve() -> None:
    for line in sys.stdin:
        _ready.wait()
        print(json.dumps(dpg.get_frame_count() if line.strip() == "frame" else _visible_widgets()), flush=True)


if __name__ == "__main__":
    dpg.show_viewport = _show_and_tell
    threading.Thread(target=_serve, daemon=True).start()
    raise SystemExit(main(sys.argv[1]))
