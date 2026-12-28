"""Open one folder as an infinite canvas: python -m workspace_shell_dpg [--graph | --list | --table | --3d] [--group ID] [--view NAME] [FOLDER]"""

import argparse

from workspace_shell_dpg.adapter_dpg import main


# Start the shell with what is given on the command line.
def run() -> int:
    parser = argparse.ArgumentParser(prog="workspace_shell_dpg", description="Open one folder as an infinite canvas.")
    parser.add_argument("folder", nargs="?", help="the folder to open; this one when left out")
    shown = parser.add_mutually_exclusive_group()
    shown.add_argument("--graph", dest="shown", action="store_const", const="graph", help="show the relations as a graph")
    shown.add_argument("--list", dest="shown", action="store_const", const="list", help="show the cards as a list")
    shown.add_argument("--table", dest="shown", action="store_const", const="table", help="show the cards as a table")
    shown.add_argument("--3d", dest="shown", action="store_const", const="3d", help="fly through everything here and in the folders below")
    parser.add_argument("--group", metavar="ID", help="show only the inside of this group")
    parser.add_argument("--view", metavar="NAME", help="use this saved view")
    given = parser.parse_args()
    return main(given.folder, given.shown or "canvas", given.group, given.view)


# Run the canvas shell when this module is executed as a script.
if __name__ == "__main__":
    raise SystemExit(run())
