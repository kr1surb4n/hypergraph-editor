# Manual tests (Gherkin)

These need a real window and a human; the automated suite does not replace them, so tick each scenario as you run it.

The fixture's saved canvas gives its nodes rea


## How to run

# Ensure you're set up with tests and venv:
./tasks.sh venv    # (creates .venv if needed, installs lib + dpg)

# Run on a fresh copy of the fixture so you don't touch the committed files:
cp -a /home/kris/00___Castle/07__WorkShops/hypergraph/hypergraph-easy-library/tests/fixture_folder /tmp/opencode/manual-fixture
cp -a hypergraph-easy-library/tests/fixture_folder /tmp/opencode/manual-fixture
.venv/bin/python -m editor /tmp/opencode/manual-fixture

## Feature: Open Project Folder

### Scenario: Open fixture folder from CLI

- **Given** the editor is installed
- **And** I am in a terminal with display
- **When** I run `python -m editor /path/to/fixture_folder`
- **Then** a window titled "Hypergraph Editor" opens
- **And** I see nodes for: readme.md, run.sh, note.txt, img.png, sub_a, sub_c, sub_empty, sub_unreachable
- **And** each node has a unique position (not all at 0,0)
- **And** `.canvas/` is NOT visible as a node

- Checked on: ____________  result: ___OK_

### Scenario: Open via PROJECT_FOLDER env var

- **Given** PROJECT_FOLDER=/path/to/fixture_folder/sub_c
- **When** I run `python -m editor`
- **Then** the window shows sub_c contents: file.md, file.txt, file.py
- **And** .env is visible (not hidden)

- Checked on: ____________  result: __OK__

### Scenario: Open via .env in cwd

- **Given** I am in /path/to/fixture_folder/sub_c
- **And** .env contains PROJECT_FOLDER=/path/to/fixture_folder/sub_c
- **When** I run `python -m editor`
- **Then** the window shows sub_c contents

- Checked on: ____________  result: __OK__

## Feature: Drag Node

### Scenario: Drag a file node

- **Given** the editor is open on fixture_folder
- **And** "readme.md" is at initial position (x1, y1)
- **When** I click and drag "readme.md" to a new position
- **And** I release the mouse
- **Then** "readme.md" stays at the new position
- **And** its presentation.x/y are updated

- Checked on: ____________  result: __OK__

### Scenario: Drag persists after close/reopen

- **Given** I dragged "readme.md" to (100, 200)
- **And** I close the window
- **When** I reopen the editor on the same folder
- **Then** "readme.md" is at (100, 200)

- Checked on: ____________  result: _OK__

## Feature: Create Note

### Scenario: Add note via right-click menu

- **Given** the editor is open on fixture_folder
- **When** I right-click on empty canvas area
- **And** I select "Add Note"
- **Then** a new note node appears at the cursor position
- **And** it has empty text
- **When** I type "my note text" in the note
- **And** I close and reopen the editor
- **Then** the note still exists with "my note text"

- Checked on: ____________  result: _BAD___

## Feature: Create Box (Group)

### Scenario: Create box around two nodes

- **Given** the editor is open on fixture_folder
- **And** "readme.md" and "run.sh" are visible
- **When** I select both nodes (shift-click)
- **And** I click "Add Box" in toolbar
- **Then** a new box node appears containing both
- **And** the box has name "group"
- **And** the original nodes are members of the box

- Checked on: ____________  result: __BAD__

## Feature: Open/Close Box

### Scenario: Open sub_a box

- **Given** the editor is open on fixture_folder
- **And** "sub_a" is a closed box node
- **When** I double-click "sub_a" (or click "Open")
- **Then** "sub_a" disappears as a single node
- **And** its children (file.md, file.txt, file.py, sub_b) appear
- **And** they are positioned at sub_a's origin

- Checked on: ____________  result: _BAD___

### Scenario: Close restores box position

- **Given** I opened "sub_a" and moved its children
- **When** I click "Close" on "sub_a"
- **Then** "sub_a" reappears as a single node
- **And** its position is unchanged from before opening

- Checked on: ____________  result: _BAD___

## Feature: Save/Load Persistence

### Scenario: Positions saved to .canvas/canvas.json

- **Given** I dragged nodes to new positions
- **When** I close the editor
- **Then** .canvas/canvas.json exists
- **And** it contains the new presentation.x/y for each element

- Checked on: ____________  result: _OK___

### Scenario: Positions restored on load

- **Given** .canvas/canvas.json has saved positions
- **When** I open the editor on that folder
- **Then** nodes appear at their saved positions

- Checked on: ____________  result: ___OK_
