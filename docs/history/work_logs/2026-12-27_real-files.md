# Changing real files — 2026-12-27

**Asked:** step 9. Decided earlier by the user: locked, unlocked per card.

**Own calls, proposed before:** delete means the desktop trash; leaving or reloading the canvas locks again. New: copying needs no unlocking.

**Done**

1. Design: `docs/design/slices/2026-12-27-real-files-design.md`.
2. The lock sits in the core policy, so no command that changes a file can go around it.
3. `files.py`: rename and move refuse a taken name inside the system call itself; trash as the desktop standard describes it; every change can be taken back or refuses with a reason.
4. File commands can now be undone. The old rule "file commands are never undoable" was replaced on purpose, with its test.
5. Tests use a throwaway trash, never the real one (`tests/conftest.py`).

**Checked:** all tests; pictures of the real window; the real trash got nothing from the tests.
