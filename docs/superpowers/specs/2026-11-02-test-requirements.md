# Test Requirements Index — 2026-11-02 test rework

This is the requirements index for the test rework. It lists the requirements (R1–R28) that every test in the reworked suite must name in a comment.

The Gherkin scenarios in `IMPLEMENTATION_PLAN.md` are the human partner's manual checklist, and are a source for these ids, not something the automated suite claims to replace. Every test carries a one-line `# R#:` comment naming its requirement.

| Id | Requirement | Source | Owning test file(s) |
| --- | --- | --- | --- |
| R1 | listing skips .canvas and symlinks | §10 | tests/unit/test_listing.py |
| R2 | hidden entries arrive hidden | §10 | tests/unit/test_listing.py, tests/unit/test_canvas.py |
| R3 | an unreadable subfolder lists nothing and does not crash | §10 | tests/unit/test_listing.py |
| R4 | an element id is deterministic for one canvas and relative path | §10 | tests/unit/test_model.py |
| R5 | element JSON keeps keys it does not know | §10 | tests/unit/test_model.py |
| R6 | a folder entry becomes a closed box | §10 | tests/unit/test_canvas.py |
| R7 | opening a box shows members at the box origin | §10 | tests/unit/test_canvas.py |
| R8 | closing a box restores its position and closed state | §10 | tests/unit/test_canvas.py |
| R9 | boxes nest | §10 | tests/unit/test_canvas.py |
| R10 | a relation is an element with two or more members | §10 | tests/unit/test_relations.py |
| R11 | a relation is visible only where all its members are visible | §10 | tests/unit/test_relations.py |
| R12 | the ancestor chain stops at the plateau | §10 | tests/unit/test_relations.py |
| R13 | a rename keeps the element id via the fingerprint | §10 | tests/unit/test_identity.py |
| R14 | a deleted file is marked missing and its relation survives | §10 | tests/unit/test_identity.py |
| R15 | save is atomic and load without a sidecar writes nothing | §10 | tests/unit/test_store.py |
| R16 | unknown top-level keys survive a store round-trip | §10 | tests/unit/test_store.py |
| R17 | a note keeps its id, text and position across save/load | §10 | tests/unit/test_canvas.py |
| R18 | opening the fixture shows its files and folders, not .canvas or the symlink | §10.10 + fixture | tests/test_fixture.py, tests/acceptance/test_open_folder.py |
| R19 | the entry point resolves CLI > PROJECT_FOLDER > .env > cwd | §13 M2 + Gherkin: Open Project Folder | tests/unit/test_entry.py |
| R20 | default layout is a dynamic grid over files and closed boxes only | §13 M2 | tests/unit/test_layout.py |
| R21 | dragging an element by id changes its position and persists | §13 M2 + Gherkin: Drag Node | tests/unit/test_actions.py, tests/acceptance/test_editor_session.py |
| R22 | a box groups selected elements and persists | §13 M2 + Gherkin: Create Box (Group) | tests/unit/test_actions.py, tests/acceptance/test_editor_session.py |
| R23 | a note is created at the cursor and persists | §13 M2 + Gherkin: Create Note | tests/unit/test_actions.py, tests/acceptance/test_editor_session.py |
| R24 | opening and closing a box from the editor persists the state | §13 M2 + Gherkin: Open/Close Box | tests/acceptance/test_editor_session.py |
| R25 | apply(op) validates the op and records clock and actor | §12 | tests/unit/test_merge.py |
| R26 | merge picks the higher (clock, actor) per field | §12 | tests/unit/test_merge.py |
| R27 | a tombstone deletes an element in every merge | §12 | tests/unit/test_merge.py |
| R28 | merge keeps unknown top-level keys, elements and list members | §12 | tests/unit/test_merge.py |

## Not covered here

The Gherkin scenarios that still need a real window and stay manual are:

- "Open fixture folder from CLI"
- "Open via PROJECT_FOLDER env var"
- "Open via .env in cwd"
- "Drag a file node" (mouse drag)
- "Drag persists after close/reopen"
- "Add note via right-click menu"
- "Create box around two nodes" (toolbar)
- "Open sub_a box" (double-click)
- "Close restores box position"
- "Positions saved to .canvas/canvas.json"
- "Positions restored on load"
