# Code of other projects is downloaded by the user (2026-12-29)

**Wish of the user:** the code of other projects is downloaded by some action of the user, so that this project does not have to follow their licences.

**Done:** the files of Django and bash are gone from `examples/demo/`. Their canvases have a card, *Download Django* and *Download bash*, that waits for *Run*. `examples/get_sources.py` gets the official archive, compares its checksum, takes out a few files with their licence, and arranges the canvases.

**Decisions:** the versions are fixed (Django 5.2.9, bash 5.3), because only then the checksum can be compared. Files that are there are never written over.

**Checks:** both cards were run with the mouse in the real window and downloaded the real archives. The tests use small archives made on the spot: wrong archive, no connection, files that must not be taken, a second download.

**Found on the way:** `test_new_file` failed once. It typed before the text had the keyboard, so the first letter was lost. Typing in window tests now waits until the text listens; 60 runs under load passed.

**Open:** the commit c88518c still has the old files. Taking them out means rewriting the history, which the user decides.

## Summary

**Django and bash are no longer part of the project. You download them with one click in the demo.**

1. Run `./tasks.sh demo --fresh` (your old demo is kept beside the new one).
2. Click *Django*.
3. Right-click the card *Download Django* → **Run**. It downloads 11 MB from the official site, and the canvas fills by itself.

*bash, in C* works the same way. I ran both cards in the real window, and all 2011 tests pass.

- Nothing is downloaded before you press *Run*.
- The archive is checked against a fixed checksum, and a different one is refused.
- Only a few files are kept, with their licence. The licence still applies to the downloaded files, but your project no longer passes them on.

**One thing is left:** the files are still in an older commit in the git history. If you publish the project with its history, they go along. This copy was never pushed anywhere, so I can rewrite the last few commits safely. I would keep a backup branch until you say it can go.

Do you want me to rewrite the git history of `hypergraph-v2` so that the Django and bash files are gone from it?
