# Code of other projects is downloaded, not kept here

**Goal:** the project passes on nothing that belongs to others. Who wants to take Django or bash apart gets them with one *Run*.

- The canvases *Django* and *bash, in C* have a command card, *Download …*. Nothing is downloaded before somebody presses *Run* on it.
- `examples/get_sources.py` gets the official archive (PyPI, ftp.gnu.org) and compares its SHA-256 with the one written in the script. Another archive is refused.
- Only the few files that the demo needs are taken out, together with their licence. Then their canvases are arranged as before.
- Files that are there are never written over. Without internet it says so and changes nothing.
- Tests use small archives made on the spot, and never the internet.
