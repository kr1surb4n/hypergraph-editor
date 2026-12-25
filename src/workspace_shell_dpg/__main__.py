"""Open one folder as an infinite canvas: python -m workspace_shell_dpg [FOLDER]"""

import sys

from workspace_shell_dpg.adapter_dpg import main


# Start the shell with the folder given on the command line, if there is one.
def run() -> int:
    return main(sys.argv[1] if len(sys.argv) > 1 else None)


# Run the canvas shell when this module is executed as a script.
if __name__ == "__main__":
    raise SystemExit(run())
