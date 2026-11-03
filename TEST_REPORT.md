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
| Add note via right-click menu | ☐ pass ❌ fail | I3 fixed on m2-editor-polish (add_input_text + edit_note); sync down and retest |

## Feature: Create Box

| Scenario | Result | Notes / what felt wrong |
|---|---|---|
| Create box around two nodes | ☐ pass ❌ fail | I0 fixed on m2-editor-polish (alias mapping via get_item_alias); sync down and retest |

## Feature: Open/Close Box

| Scenario | Result | Notes / what felt wrong |
|---|---|---|
| Open sub_a box | ☐ pass ❌ fail | I1 fixed on m2-editor-polish (global double-click + rect hit-test); sync down and retest |
| Close restores box position | ☐ pass ❌ fail | I1 fixed on m2-editor-polish; sync down and retest |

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
7. no toolbar — fixed on m2-editor-polish (I2: node editor positioned below toolbar)


## Sync when done

```
git push sync m2-canvas    # send your branch back to the hub
```
