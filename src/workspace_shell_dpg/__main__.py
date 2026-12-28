"""Open one folder as an infinite canvas: python -m workspace_shell_dpg [--graph] [--group ID] [FOLDER]"""

import argparse

from workspace_shell_dpg.adapter_dpg import main


# Start the shell with what is given on the command line.
def run() -> int:
    parser = argparse.ArgumentParser(prog="workspace_shell_dpg", description="Open one folder as an infinite canvas.")
    parser.add_argument("folder", nargs="?", help="the folder to open; this one when left out")
    parser.add_argument("--graph", action="store_true", help="show the relations as a graph")
    parser.add_argument("--group", metavar="ID", help="show only the inside of this group")
    given = parser.parse_args()
    return main(given.folder, "graph" if given.graph else "canvas", given.group)


# Run the canvas shell when this module is executed as a script.
if __name__ == "__main__":
    raise SystemExit(run())
