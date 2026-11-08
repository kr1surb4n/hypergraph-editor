# IMPLEMENTATION PLAN — Updated (After Your Feedback)

## Your Decisions Incorporated

| Item | Decision |
|------|----------|
| 1. Layout order | Nodes within a group first, then folders |
| 2. Entry point | After fixture, CLI → env → .env → cwd |
| 3. Test 38 (apply) | Explain what an "op" is |
| 4. Notes | Right-click menu creates elements under cursor. Toolbar center, on top. Need function for creating note nodes |
| 5. Grid | **No fixed `cols=4`** — dynamic based on visible count |
| 6. AGENTS.md | Add testing discipline rules |
| 7. Manual tests | Gherkin syntax, after entry point |

---

## What Is an "op"? (Test 38)

An **op** (operation) is a single, atomic mutation on the canvas document. Every change goes through `apply(op)` — this is the CRDT seam (design §12).

**Op shape:**
```python
{
    "op": "set",           # "set" | "add" | "remove" | "delete"
    "id": "element-uuid",  # target element id
    "field": "presentation.x",  # dot-path to field
    "value": 42.0,         # new value
    "actor": "user-1",     # who made the change
    "clock": 123           # logical clock (Lamport)
}
```

**Why it matters:**
- All mutations (drag, create box, add note, hide, rename) become ops
- Ops are appended to an op log (M3)
- Merge = replay ops in clock order with LWW per field
- This is how multiple processes edit the same canvas offline and merge without conflicts

**Test 38 verifies:** `apply(op)` validates the op structure and returns it (so it can be logged).

---

## Layout Algorithm (No Fixed Columns)

```python
def apply_default_layout(canvas):
    """Arrange visible elements in a rectangle grid.
    
    Count = visible files + folders (not boxes, not relations, not notes).
    Compute cols = ceil(sqrt(count)), rows = ceil(count / cols).
    Spacing: 220×100. Origin: (50, 50).
    """
    visible = [e for e in canvas.elements.values() 
               if not e.hidden and e.kind in ("file", "folder")]
    
    count = len(visible)
    if count == 0:
        return
    
    cols = max(1, int(math.ceil(math.sqrt(count))))
    rows = int(math.ceil(count / cols))
    
    spacing_x = 220
    spacing_y = 100
    origin_x = 50
    origin_y = 50
    
    for i, el in enumerate(visible):
        col = i % cols
        row = i // cols
        el.presentation.x = origin_x + col * spacing_x
        el.presentation.y = origin_y + row * spacing_y
```

**Order:** Files/folders first (groups get layout when opened). Notes/relations/boxes added later at cursor.

---

## Notes — Function for Creating Note Nodes

**Library function (in `model.py` or `canvas.py`):**
```python
def create_note(canvas: Canvas, text: str, x: float, y: float) -> Element:
    """Create a note element at position. Returns the element."""
    note_id = str(uuid.uuid4())
    note = Element(
        id=note_id,
        kind="note",
        uri=f"free:{note_id}",
        presentation=Presentation(x=x, y=y, w=300, h=200),
        data={"text": text},
    )
    canvas.elements[note_id] = note
    return note
```

**Editor callback (right-click menu):**
- Right-click on canvas background → "Add Note"
- Creates note at mouse position with empty text
- Opens inline text editor in the note node
- User types → `data["text"]` updates
- Autosave persists it

---

## Manual Test Instructions (Gherkin Syntax)

After entry point exists, these are the manual test scenarios:

```gherkin
Feature: Open Project Folder
  As a user
  I want to open a folder as a canvas
  So I can see my files and folders as nodes

  Scenario: Open fixture folder from CLI
    Given the editor is installed
    And I am in a terminal with display
    When I run "python -m editor /path/to/fixture_folder"
    Then a window titled "Hypergraph Editor" opens
    And I see nodes for: readme.md, run.sh, note.txt, img.png, sub_a, sub_c, sub_empty, sub_unreachable
    And each node has a unique position (not all at 0,0)
    And .canvas/ is NOT visible as a node

  Scenario: Open via PROJECT_FOLDER env var
    Given PROJECT_FOLDER=/path/to/fixture_folder/sub_c
    When I run "python -m editor"
    Then the window shows sub_c contents: file.md, file.txt, file.py
    And .env is visible (not hidden)

  Scenario: Open via .env in cwd
    Given I am in /path/to/fixture_folder/sub_c
    And .env contains PROJECT_FOLDER=/path/to/fixture_folder/sub_c
    When I run "python -m editor"
    Then the window shows sub_c contents

Feature: Drag Node
  As a user
  I want to drag a node to a new position
  So I can arrange my canvas

  Scenario: Drag a file node
    Given the editor is open on fixture_folder
    And "readme.md" is at initial position (x1, y1)
    When I click and drag "readme.md" to a new position
    And I release the mouse
    Then "readme.md" stays at the new position
    And its presentation.x/y are updated

  Scenario: Drag persists after close/reopen
    Given I dragged "readme.md" to (100, 200)
    And I close the window
    When I reopen the editor on the same folder
    Then "readme.md" is at (100, 200)

Feature: Create Note
  As a user
  I want to add a note to the canvas
  So I can annotate my project

  Scenario: Add note via right-click menu
    Given the editor is open on fixture_folder
    When I right-click on empty canvas area
    And I select "Add Note"
    Then a new note node appears at the cursor position
    And it has empty text
    When I type "my note text" in the note
    And I close and reopen the editor
    Then the note still exists with "my note text"

Feature: Create Box (Group)
  As a user
  I want to group selected nodes into a box
  So I can organize related items

  Scenario: Create box around two nodes
    Given the editor is open on fixture_folder
    And "readme.md" and "run.sh" are visible
    When I select both nodes (ctrl-click, or cmd-click on macOS)
    And I click "Add Box" in toolbar
    Then a new box node appears containing both
    And the box has name "group"
    And the original nodes are members of the box

Feature: Open/Close Box
  As a user
  I want to open a folder box to see its contents
  And close it to hide them

  Scenario: Open sub_a box
    Given the editor is open on fixture_folder
    And "sub_a" is a closed box node
    When I double-click "sub_a" (or click "Open")
    Then "sub_a" disappears as a single node
    And its children (file.md, file.txt, file.py, sub_b) appear
    And they are positioned at sub_a's origin

  Scenario: Close restores box position
    Given I opened "sub_a" and moved its children
    When I click "Close" on "sub_a"
    Then "sub_a" reappears as a single node
    And its position is unchanged from before opening

Feature: Save/Load Persistence
  As a user
  I want my canvas state to persist
  So I don't lose my arrangement

  Scenario: Positions saved to .canvas/canvas.json
    Given I dragged nodes to new positions
    When I close the editor
    Then .canvas/canvas.json exists
    And it contains the new presentation.x/y for each element

  Scenario: Positions restored on load
    Given .canvas/canvas.json has saved positions
    When I open the editor on that folder
    Then nodes appear at their saved positions
```

---

## Updated Implementation Order

### Phase 1: Fixture Folder (no library changes)
- Create `tests/fixture_folder/` with exact structure
- Permanent `.canvas/canvas.json` (version=1, canvas_id="test-canvas-id")
- Add symlink, hidden file, `sub_a/.canvas/` if needed
- `test_fixture.py` validates structure

### Phase 2: Rewrite M1 Tests (32 tests)
- All use fixture with unique positions
- Each test: build from fixture, assign positions, verify
- Save/load tests read JSON directly

### Phase 3: Rewrite M2 Tests (5 tests)
- `test_m2_task1.py` — keep
- `test_m2_task2.py` — drag + box with fixture positions
- `test_m2_task3.py` — save/load with JSON verification

### Phase 4: Default Layout (nodes first, then folders)
- Add `apply_default_layout(canvas)` to `canvas.py`
- Called in `Canvas.build()` only if no `.canvas/` exists
- Dynamic cols/rows based on visible file+folder count
- Spacing 220×100, origin (50,50)

### Phase 5: GUI Entry Point
- Create `editor/__main__.py`
- Folder resolution: CLI arg → `PROJECT_FOLDER` env → `.env` in cwd → cwd
- Open DearPyGUI window with `load(folder)`
- Add toolbar (center, on top): "Add Note", "Add Box", "Add Relation", "Open/Close", "Save"

### Phase 6: Notes
- Add `create_note(canvas, text, x, y)` to library
- Right-click menu → "Add Note" at cursor
- Inline text editor in note node
- Autosave

### Phase 7: AGENTS.md Rules
- Add testing discipline rules

### Phase 8: Manual Test Document
- Write `MANUAL_TESTS.md` with Gherkin scenarios above

---

## Questions Before Phase 1

1. **Symlink in fixture?** Add `link -> ../target` for `test_listing_skips_sidecar_and_symlinks`?
2. **Hidden file?** Add `.hidden` at fixture root for `test_hidden_entries_arrive_hidden`?
3. **`sub_a/.canvas/`?** Add for `test_chain_lists_only_canvases_up_to_the_plateau`?
4. **`sub_unreachable` — chmod 000 or empty?** (Empty recommended for CI)
5. **Toolbar position:** Center top, always on top of nodes? Confirm.
6. **Note editor:** Inline text box in node, or separate pane? Inline in node.

Reply with confirmations and I'll create the fixture (Phase 1 only). Then ask before Phase 2.