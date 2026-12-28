#!/bin/sh
# Works with the to-do list of todo.py, with nothing but the shell.
set -eu
library="${HYPERGRAPH:-hypergraph}"

# One line of JSON is one question; the answer is not needed here.
echo '{"do": "join", "things": ["Paint the wall", "dry weather"], "word": "waits for"}' | "$library" talk . > /dev/null

# Say who waits for what, in the order of the alphabet.
"$library" find . --word "waits for" --words | sort
