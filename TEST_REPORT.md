# Gherkin Test Report — Hypergraph Editor Manual Pass

Fill one row per scenario. Use the `m2-canvas` copy:
```bash
cp -a hypergraph-easy-library/tests/fixture_folder /tmp/opencode/manual-fixture
.venv/bin/python -m editor /tmp/opencode/manual-fixture
```
Tick each scenario in `MANUAL_TESTS.md`, then copy the result here.

## Feature: Open Project Folder

| Scenario | Result | Notes / what felt wrong |
|---|---|---|
| Open fixture folder from CLI | ✅ pass ☐ fail | |
| Open via PROJECT_FOLDER env var | ✅ pass ☐ fail | |
| Open via .env in cwd | ✅ pass ☐ fail | |

## Feature: Drag Node

| Scenario | Result | Notes / what felt wrong |
|---|---|---|
| Drag a file node | ✅ pass ☐ fail | |
| Drag persists after close/reopen | ✅ pass ☐ fail | |

## Feature: Create Note

| Scenario | Result | Notes / what felt wrong |
|---|---|---|
| Add note via right-click menu | ☐ pass ❌ fail | Typing in the note (I3) not yet supported |

## Feature: Create Box

| Scenario | Result | Notes / what felt wrong |
|---|---|---|
| Create box around two nodes | ☐ pass ❌ fail | Add Box not yet wired (I0) |

## Feature: Open/Close Box

| Scenario | Result | Notes / what felt wrong |
|---|---|---|
| Open sub_a box | ☐ pass ❌ fail | Double-click does nothing yet (I1) |
| Close restores box position | ☐ pass ❌ fail | No Close control yet |

## Feature: Save/Load Persistence

| Scenario | Result | Notes / what felt wrong |
|---|---|---|
| Positions saved to .canvas/canvas.json | ✅ pass ☐ fail | |
| Positions restored on load | ✅ pass ☐ fail | |

## Free-form: what felt wrong

1. what is the dot looking like a port?
2. no editing text
3. no properties of the objects. no property inspector
4. can i add image and it will be a miniature image on the canvas?
5. canvas is not infinite. can't pan objects
6. i would like to change names of files or folder
7. no toolbar


## Sync when done

```
git push sync m2-canvas    # send your branch back to the hub
```
