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

## Feature: Container Windows

### Scenario: Open a container as a floating window

- **Given** the editor is open on fixture_folder
- **When** I right-click the folder box "sub_a" and select "Open Container"
- **Then** a separate floating window opens with the green open-box tint
- **And** its title reads like the box's node label ("▼ box: sub_a …")
- **And** the sub_a box node is gone from the main canvas (no duplicate)

- Checked on: ____________  result: ____

### Scenario: Move the container window and remember the position

- **Given** a container window is open
- **When** I drag the window somewhere else on the screen
- **And** I close it (double-click on the frame or the X button)
- **Then** the box node is back on the canvas
- **When** I right-click the box and "Open Container" again
- **Then** the window reopens where I dragged it, not at the old position

- Checked on: ____________  result: ____

### Scenario: Double-click the window frame closes it

- **Given** a container window is open
- **When** I double-click the window's empty frame area (not on a hosted node)
- **Then** the window closes
- **And** the box node reappears on the main canvas

- Checked on: ____________  result: ____

### Scenario: Close with the X button

- **Given** a container window is open
- **When** I press the window's X button
- **Then** the box node comes back on the main canvas, shown as closed
- **And** after reopening the editor the box stays closed

- Checked on: ____________  result: ____

### Scenario: Right-click the frame offers Close Container

- **Given** a container window is open
- **When** I right-click the window frame (not on a hosted node)
- **Then** an element menu offers "Close Container"
- **When** I select it
- **Then** the window closes and the box returns to the canvas

- Checked on: ____________  result: ____

### Scenario: Resize the window

- **Given** a container window is open
- **When** I drag its edge to resize
- **Then** the window resizes and its hosted canvas moves the child nodes as usual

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

## How to run (workspace shell / drawlist canvas)

These scenarios test the current `hypergraph-easy-library` drawlist shell (`workspace_shell_dpg`), including portal target, Enter navigation, and open-in-place projection (Slice 3). Run on a machine with a display (DPG UI smoke cannot be automated headless).

```bash
cp -a hypergraph-easy-library/tests/fixture_folder /tmp/opencode/shell-manual-fixture
mkdir -p /tmp/opencode/shell-manual-fixture/portal_dest
printf 'hello from destination\n' > /tmp/opencode/shell-manual-fixture/portal_dest/note.txt
cd hypergraph-easy-library
../.venv/bin/python -m workspace_shell_dpg /tmp/opencode/shell-manual-fixture
```

Notes:
- The shell persists view state to `.canvas/shell_canvas.json` in the opened folder.
- To retest persistence from a clean state, remove `/tmp/opencode/shell-manual-fixture/.canvas/shell_canvas.json` (and restart) or use a fresh copy.
- `portal_dest/` is a simple destination folder used by portal scenarios below (use relative path `portal_dest` when setting a target).

## Feature: Workspace shell — portal placeholder and target (Slice 1)

### Scenario: Add a portal placeholder

- **Given** the workspace shell is open on `/tmp/opencode/shell-manual-fixture`
- **When** I right-click on empty canvas
- **And** I select "Add portal placeholder"
- **Then** a new portal frame card appears at the click position
- **And** it is visually distinct as a portal placeholder
- **And** its hints/Inspect show no target (e.g. "No target") and default mode/mutability as applicable

- Checked on: ____________  result: ____

### Scenario: Set a portal target path

- **Given** a portal placeholder exists on the canvas
- **When** I right-click the portal and choose "Set target…"
- **And** I enter `portal_dest` and confirm (OK)
- **Then** the portal hints and Inspect show target `portal_dest`
- **And** the portal frame remains in place with its other metadata preserved

- Checked on: ____________  result: ____

### Scenario: Clear a portal target

- **Given** a portal has target `portal_dest`
- **When** I open "Set target…", clear the path to empty/whitespace, and confirm
- **Then** the portal target is cleared (shown as no target / stub placeholder)
- **And** the portal remains usable and selectable

- Checked on: ____________  result: ____

### Scenario: Portal target persists across restart

- **Given** a portal target is set to `portal_dest`
- **When** I close the shell and reopen it on the same folder
- **Then** the portal still shows target `portal_dest`

- Checked on: ____________  result: ____

## Feature: Workspace shell — portal Enter navigation and breadcrumbs (Slice 2)

### Scenario: Enter a portal with a valid folder target

- **Given** a portal targets existing folder `portal_dest`
- **When** I right-click the portal and choose "Enter"
- **Then** the canvas switches to the `portal_dest` folder view
- **And** I can see `note.txt` (and any saved layout for that folder) in the entered canvas
- **And** a breadcrumb trail is shown for navigation

- Checked on: ____________  result: ____

### Scenario: Navigate back via breadcrumbs

- **Given** I entered `portal_dest` from the root canvas via a portal
- **When** I click the previous/root breadcrumb
- **Then** I return to the original canvas
- **And** the portal, its placement, and its target are preserved

- Checked on: ____________  result: ____

### Scenario: Enter fails clearly for unset or missing target

- **Given** a portal with no target (or a target path that does not exist / is not a folder)
- **When** I choose "Enter" from the portal menu
- **Then** a clear message/status indicates the destination cannot be entered
- **And** the current canvas does not change

- Checked on: ____________  result: ____

## Feature: Workspace shell — portal open-in-place projection (Slice 3)

### Scenario: Open in place shows a live read-only embedded view

- **Given** a portal on the root canvas targets existing folder `portal_dest` (which contains `note.txt`)
- **When** I right-click the portal and choose "Open in place"
- **Then** the menu toggle changes to "Close projection" for that portal
- **And** the portal frame shows embedded content from `portal_dest` inside its inner area
- **And** the projected content is visually contained/clipped to the portal frame (not spilling over the canvas)
- **And** the main canvas outside the portal is unchanged

- Checked on: ____________  result: ____

### Scenario: Inner wheel zoom is independent of the main canvas

- **Given** a portal projection is open on a valid folder target
- **And** I note the current main-canvas zoom/view
- **When** I move the pointer over the portal’s inner projected content and use the mouse wheel
- **Then** the projected view zooms in/out inside the portal (anchored/portal-local camera)
- **And** the main canvas zoom/pan does not change

- Checked on: ____________  result: ____

### Scenario: Inner drag pans the projected view only

- **Given** a portal projection is open and zoomed or positioned so panning is observable
- **When** I left-drag inside the portal’s inner projected content
- **Then** the projected view pans inside the portal
- **And** projected items are not selected, moved, or edited
- **And** the portal frame itself does not move as a result of that inner drag
- **And** the main canvas does not pan

- Checked on: ____________  result: ____

### Scenario: Portal frame interactions still work while projection is open

- **Given** a portal projection is open
- **When** I drag the portal frame/chrome outside the inner content area
- **Then** the portal card moves on the main canvas as usual
- **When** I drag the portal resize handle (bottom-right)
- **Then** the portal resizes (resize handle wins over inner-content interaction)
- **And** the projected content remains confined to the resized inner area

- Checked on: ____________  result: ____

### Scenario: Portal context menu remains available

- **Given** a portal projection is open
- **When** I right-click the portal
- **Then** the portal context menu opens (including "Close projection", "Set target…", "Enter", "Inspect" as applicable)
- **And** projected items inside do not open their own context menus

- Checked on: ____________  result: ____

### Scenario: Close and reopen projection preserves portal-local camera

- **Given** a portal projection is open and I have panned/zoomed the inner view
- **When** I choose "Close projection"
- **Then** the portal returns to its closed placeholder/hints view
- **When** I choose "Open in place" again on the same portal
- **Then** the projection reopens with the previously saved inner pan/zoom (camera restored)

- Checked on: ____________  result: ____

### Scenario: Projection state and camera persist across restart

- **Given** a portal projection is open with a non-default inner pan/zoom
- **When** I close the shell and reopen it on the same folder
- **Then** the portal projection open state is restored
- **And** the inner pan/zoom camera is restored

- Checked on: ____________  result: ____

### Scenario: Open in place with unset or missing target shows clear status

- **Given** a portal with no target, or a target path that does not exist / is not a directory
- **When** I choose "Open in place"
- **Then** the portal shows a clear in-frame status (e.g. no target / target folder not found) instead of projected content
- **And** the shell does not crash and main canvas interactions remain usable

- Checked on: ____________  result: ____

### Scenario: Projected content is read-only and non-interactive

- **Given** a portal projection is open showing destination items
- **When** I attempt to select, drag, resize, or edit items inside the projected view
- **Then** no projected item is selected, moved, resized, or edited
- **And** no projected item mutation or projected-canvas persistence occurs (filesystem unchanged except normal current-canvas `.canvas` saves if applicable)

- Checked on: ____________  result: ____
