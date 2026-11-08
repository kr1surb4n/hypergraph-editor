# Manual tests (Gherkin)

These need a real window and a human; the automated suite does not replace them, so tick each scenario as you run it.

The fixture's saved canvas gives its nodes real positions.


## How to run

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

- Checked on: ____________  result: ____

### Scenario: Open via PROJECT_FOLDER env var

- **Given** PROJECT_FOLDER=/path/to/fixture_folder/sub_c
- **When** I run `python -m editor`
- **Then** the window shows sub_c contents: file.md, file.txt, file.py
- **And** .env is visible (not hidden)

- Checked on: ____________  result: ____

### Scenario: Open via .env in cwd

- **Given** I am in /path/to/fixture_folder/sub_c
- **And** .env contains PROJECT_FOLDER=/path/to/fixture_folder/sub_c
- **When** I run `python -m editor`
- **Then** the window shows sub_c contents

- Checked on: ____________  result: ____

## Feature: Drag Node

### Scenario: Drag a file node

- **Given** the editor is open on fixture_folder
- **And** "readme.md" is at initial position (x1, y1)
- **When** I click and drag "readme.md" to a new position
- **And** I release the mouse
- **Then** "readme.md" stays at the new position
- **And** its presentation.x/y are updated

- Checked on: ____________  result: ____

### Scenario: Drag persists after close/reopen

- **Given** I dragged "readme.md" to (100, 200)
- **And** I close the window
- **When** I reopen the editor on the same folder
- **Then** "readme.md" is at (100, 200)

- Checked on: ____________  result: ____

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

- Checked on: ____________  result: ____

## Feature: Create Box (Group)

### Scenario: Create box around two nodes

- **Given** the editor is open on fixture_folder
- **And** "readme.md" and "run.sh" are visible
- **When** I select both nodes (ctrl-click, or cmd-click on macOS)
- **And** I click "Add Box" in toolbar
- **Then** a new box node appears containing both
- **And** the box has name "group"
- **And** the original nodes are members of the box

- Checked on: ____________  result: ____

## Feature: Open/Close Box

### Scenario: Open sub_a box

- **Given** the editor is open on fixture_folder
- **And** "sub_a" is a closed box node
- **When** I double-click "sub_a" (or click "Open")
- **Then** "sub_a" disappears as a single node
- **And** its children (file.md, file.txt, file.py, sub_b) appear
- **And** they are positioned at sub_a's origin

- Checked on: ____________  result: ____

### Scenario: Close restores box position

- **Given** I opened "sub_a" and moved its children
- **When** I click "Close" on "sub_a"
- **Then** "sub_a" reappears as a single node
- **And** its position is unchanged from before opening

- Checked on: ____________  result: ____

## Feature: Context Menus (group-element)

### Scenario: Right-click a group-box and close it

- **Given** the editor is open on fixture_folder
- **And** I created a group-box around two visible nodes
- **When** I right-click the group-box
- **And** I select "Close Group"
- **Then** the group-box becomes closed (blue)
- **And** its member nodes are hidden from the view
- **And** the group-box itself stays visible

- Checked on: ____________  result: ____

### Scenario: Right-click a closed group-box and open it

- **Given** I closed a group-box with "Close Group"
- **When** I right-click the closed group-box
- **And** I select "Open Group"
- **Then** the group-box becomes open again and its members return to the view

- Checked on: ____________  result: ____

### Scenario: Right-click a group member and leave the group

- **Given** I created a group-box around two nodes
- **When** I right-click one member node
- **And** I select "Leave Group"
- **Then** that member is unstamped from the group
- **And** the group keeps its other members
- **And** a re-right-click on the same member offers no "Leave Group" anymore

- Checked on: ____________  result: ____

### Scenario: Right-click a folder box opens it in a container view

- **Given** the editor is open on fixture_folder
- **And** a folder box (e.g. "sub_a") is closed
- **When** I right-click the folder box
- **And** I select "Open Container"
- **Then** a child window hosting a node editor opens showing the folder's child canvas
- **And** no tab is created

- Checked on: ____________  result: ____

### Scenario: Right-click a folder box opens its child canvas in a tab

- **Given** the editor is open on fixture_folder
- **And** a folder box (e.g. "sub_a") is closed
- **When** I right-click the folder box
- **And** I select "Open in Tab"
- **Then** a new tab opens showing the folder's child canvas

- Checked on: ____________  result: ____

## Feature: Save/Load Persistence

### Scenario: Positions saved to .canvas/canvas.json

- **Given** I dragged nodes to new positions
- **When** I close the editor
- **Then** .canvas/canvas.json exists
- **And** it contains the new presentation.x/y for each element

- Checked on: ____________  result: ____

### Scenario: Positions restored on load

- **Given** .canvas/canvas.json has saved positions
- **When** I open the editor on that folder
- **Then** nodes appear at their saved positions

- Checked on: ____________  result: ____

## Feature: Container Box (Open Box with Children)

### Scenario: Open box shows as container with children inside

- **Given** the editor is open on fixture_folder
- **And** "sub_a" is a closed box node
- **When** I double-click "sub_a"
- **Then** "sub_a" stays visible as a container node (labeled with "▼")
- **And** its children (file.md, file.txt, file.py, sub_b) appear inside it
- **And** children are positioned at relative origin (0,0) within the box
- **And** the box has a distinct green-tinted theme

- Checked on: ____________  result: ____

### Scenario: Drag open box moves children together

- **Given** I opened "sub_a" and see its children inside
- **When** I click and drag the "▼ sub_a" container node
- **Then** all children move together with the box
- **And** children maintain their relative positions inside the box
- **When** I release the mouse
- **Then** all positions are saved

- Checked on: ____________  result: ____

### Scenario: Drag child clamps to box bounds

- **Given** I opened "sub_a" and see its children inside
- **When** I click and drag a child node (e.g., "file.md") toward the box edge
- **And** I try to drag it outside the box boundary
- **Then** the child stops at the box boundary (cannot leave the box)
- **And** its position is clamped to stay fully inside the box

- Checked on: ____________  result: ____

### Scenario: Resize box clamps children

- **Given** I opened "sub_a" and see its children inside
- **When** I resize the "▼ sub_a" box smaller by dragging its corner
- **Then** any children that would be outside the new bounds are clamped inside
- **And** children fully inside the new bounds stay at their relative positions
- **When** I release the mouse
- **Then** all positions are saved

- Checked on: ____________  result: ____

### Scenario: Close box restores absolute positions

- **Given** I opened "sub_a", moved the box and/or its children
- **When** I double-click "sub_a" (or click "Close")
- **Then** "sub_a" reappears as a single closed box node
- **And** its position is at the absolute location where the container was
- **And** children are no longer visible in the parent canvas

- Checked on: ____________  result: ____
