"""Tells every change in a folder as it happens, no matter which program or window makes it.

    python watcher.py [FOLDER]
"""

import sys

from hypergraph_library import Hypergraph

try:
    for came, went in Hypergraph(*sys.argv[1:2]).watch():
        for relation in came:
            print("+", relation, flush=True)
        for relation in went:
            print("-", relation, flush=True)
except KeyboardInterrupt:
    # Ctrl+C is the usual way to end it.
    pass
