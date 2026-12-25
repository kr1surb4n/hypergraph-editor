# Test Rework and Editor Wiring — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remake the M1/M2/M3 tests so they describe real behaviour, in two deliberate isolation tiers, and wire the editor to the behaviour they pin.

**Architecture:** Three test layers, chosen on purpose:
- **A (requirements-first):** `docs/superpowers/specs/2026-11-02-test-requirements.md` is the source list. Every test name names an `R#`; assertions come from the Gherkin scenarios, not from today's code.
- **B (repair-and-extend):** the working M1 unit tests are kept, not discarded. They move to `tests/unit/` and stay isolated with `tmp_path`.
- **C (plan-as-written, weak isolation):** `tests/acceptance/` runs against one session copy of the committed fixture folder, mutates it across ordered scenarios, and mirrors what a user does in the editor.

The editor gets a thin action layer (`editor/actions.py`) that every GUI callback calls, so the behaviour is testable without a display. The DearPyGUI window stays a dumb adapter.

**Tech Stack:** Python 3.13, pytest, DearPyGUI 2.3.1 (venv only), `hypergraph_easy`.

**Spec:** `docs/superpowers/specs/2026-10-30-hypergraph-workbench-design.md` (M2/M3 rows in §13, §12 for merge), `IMPLEMENTATION_PLAN.md` (Gherkin scenarios), `work_logs/2026-11-02_20-24_plan-assessment.md` (defects found).

## Global Constraints

- Python 3.13 on Linux; all commands run in `.venv`.
- `hypergraph_easy` imports no UI and no third-party package; DearPyGUI lives only under `editor/`.
- Test tiers: `tests/unit/` is isolated (`tmp_path`, safe in any order); `tests/acceptance/` is ordered and shares one fixture copy by design.
- No test may edit the committed fixture folder; acceptance works on a session copy.
- Fixture canvas ids are fixed UUID strings, never arbitrary text.
- Storage path stays `<folder>/.canvas/canvas.json`; nothing outside `.canvas/` is written.
- Every test docstring starts with its `R#` from the requirements index.
- Tests assert product behaviour: no `x += 30; assert x == 40`, no `assert callable(fn)`.

## Review Focus

1. **Fixture sidecar with a non-UUID id** — `Canvas.load()` must work on the committed fixture; today it raises `ValueError`.
2. **Default layout and folder boxes** — `Canvas.build` renames folder elements to `kind="box"`, so a layout filter on `"folder"` silently skips them.
3. **Fresh venv** — `./tasks.sh venv` must install the package and DearPyGUI; today a clean clone cannot import either.
4. **`.env` parsing** — quotes, comments, blank lines and a missing key must not crash the entry point.
5. **Order-dependent acceptance** — a single acceptance test run alone may fail; the tier must be run whole, and say so.

---

### Task 1: Requirements index

**Files:**
- Create: `docs/superpowers/specs/2026-11-02-test-requirements.md`

**Interfaces:**
- Produces: requirement ids `R1`–`R28` that every later test docstring names.

- [ ] **Step 1: Write the index**

One table row per requirement: `R#`, plain-English requirement, source (design section or Gherkin scenario), owning test file. The Gherkin scenarios in `IMPLEMENTATION_PLAN.md` are the human's manual checklist; they are a source for these ids, not something the automated suite claims to replace. Use exactly these ids:

```
R1  listing skips .canvas and symlinks
R2  hidden entries arrive hidden
R3  an unreadable subfolder lists nothing and does not crash
R4  an element id is deterministic for one canvas and relative path
R5  element JSON keeps keys it does not know
R6  a folder entry becomes a closed box
R7  opening a box shows members at the box origin
R8  closing a box restores its position and closed state
R9  boxes nest
R10 a relation is an element with two or more members
R11 a relation is visible only where all its members are visible
R12 the ancestor chain stops at the plateau
R13 a rename keeps the element id via the fingerprint
R14 a deleted file is marked missing and its relation survives
R15 save is atomic and load without a sidecar writes nothing
R16 unknown top-level keys survive a store round-trip
R17 a note keeps its id, text and position across save/load
R18 opening the fixture shows its files and folders, not .canvas or the symlink
R19 the entry point resolves CLI > PROJECT_FOLDER > .env > cwd
R20 default layout is a dynamic grid over files and closed boxes only
R21 dragging an element by id changes its position and persists
R22 a box groups selected elements and persists
R23 a note is created at the cursor and persists
R24 opening and closing a box from the editor persists the state
R25 apply(op) validates the op and records clock and actor
R26 merge picks the higher (clock, actor) per field
R27 a tombstone deletes an element in every merge
R28 merge keeps unknown top-level keys, elements and list members
```

- [ ] **Step 2: Commit**

```bash
git add docs/superpowers/specs/2026-11-02-test-requirements.md
git commit -m "docs(spec): requirement index for the test rework"
```

---

### Task 2: Harness that a fresh clone can run

**Files:**
- Modify: `tasks.sh`
- Modify: `hypergraph-easy-library/pyproject.toml`
- Test: `hypergraph-easy-library/tests/` (existing suite must still pass)

**Interfaces:**
- Produces: `./tasks.sh venv|test|test-unit|test-acceptance`; pytest markers `acceptance` and `gui`.

- [ ] **Step 1: Register the markers**

In `[tool.pytest.ini_options]` add:

```toml
markers = [
    "acceptance: ordered, weak isolation, runs against a session copy of the fixture",
    "gui: needs a display; skipped without one",
]
```

- [ ] **Step 2: Fix `tasks.sh venv`**

Install the library editable and pin the GUI package:

```bash
setup_venv() {
    if [ ! -x "$VENV/bin/pytest" ]; then
        python3 -m venv "$VENV"
        "$VENV/bin/pip" -q install -e "$LIB[dev]" "dearpygui==2.3.1"
    fi
}
```

Split the run targets so the weak tier is explicit:

```bash
test_unit()       { setup_venv; cd "$HERE"; "$VENV/bin/pytest" "$LIB/tests" -q -m "not acceptance"; }
test_acceptance() { setup_venv; cd "$HERE"; "$VENV/bin/pytest" "$LIB/tests" -q -m acceptance; }
```

Add cases `test-unit`, `test-acceptance`, keep `test` running the whole suite.

- [ ] **Step 3: Verify on a fresh venv**

Run: `rm -rf .venv && ./tasks.sh venv && ./tasks.sh test`
Expected: install succeeds; `39 passed`; no import errors.

- [ ] **Step 4: Commit**

```bash
git add tasks.sh hypergraph-easy-library/pyproject.toml
git commit -m "chore(test): editable install + GUI pin + tier targets"
```

---

### Task 3: Repair the fixture (Phase 1 redone)

**Files:**
- Create: `hypergraph-easy-library/tests/conftest.py`
- Modify: `hypergraph-easy-library/tests/fixture_folder/.canvas/canvas.json`
- Modify: `hypergraph-easy-library/tests/fixture_folder/sub_a/.canvas/canvas.json`
- Modify: `hypergraph-easy-library/tests/fixture_folder/link_to_readme.md`
- Test: `hypergraph-easy-library/tests/test_fixture.py`

**Interfaces:**
- Produces: `tests/conftest.py` exports `FIXTURE = Path(__file__).parent / "fixture_folder"`, root id `11111111-1111-4111-8111-111111111111`, `sub_a` id `22222222-2222-4222-8222-222222222222`.

- [ ] **Step 1: Write the failing test**

```python
# R18: the committed fixture loads and shows the world, not our own files.
def test_fixture_loads_with_uuid_ids():
    canvas = load(FIXTURE)
    assert canvas.canvas_id == "11111111-1111-4111-8111-111111111111"
# R18: exactly the visible entries, with hidden and sidecar handled.
def test_fixture_node_set():
    canvas = load(FIXTURE)
    assert {e.uri for e in canvas.elements.values()} == {
        ".hidden", "img.png", "note.txt", "readme.md", "run.sh",
        "sub_a", "sub_c", "sub_empty", "sub_unreachable",
    }
    assert canvas.element(".hidden").hidden is True

# R18: links are not drawn, and the symlink still points inside the fixture.
def test_fixture_symlink_is_skipped_and_not_dangling():
    assert (FIXTURE / "link_to_readme.md").exists()
    assert (FIXTURE / "link_to_readme.md").resolve() == (FIXTURE / "readme.md").resolve()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && pytest tests/test_fixture.py -v`
Expected: FAIL with `ValueError: badly formed hexadecimal UUID string`.

- [ ] **Step 3: Fix the fixture**

Set root `canvas.json` to `{"version":1,"canvas_id":"11111111-1111-4111-8111-111111111111","elements":[],"settings":{}}`, `sub_a` to the `2222…` id, and replace the symlink with `ln -sf readme.md link_to_readme.md`.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd hypergraph-easy-library && pytest tests/test_fixture.py -v`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/tests/fixture_folder hypergraph-easy-library/tests/test_fixture.py
git commit -m "fix(fixture): uuid canvas ids, working symlink, structure test"
```

---

### Task 4: Split the suite into tiers and retire the tautologies

**Files:**
- Move: `tests/test_model.py`, `test_listing.py`, `test_canvas.py`, `test_store.py`, `test_identity.py`, `test_relations.py` → `tests/unit/`
- Move: `tests/test_m1_acceptance.py` → `tests/acceptance/`
- Delete: `tests/test_m2_task1.py`, `test_m2_task2.py`, `test_m2_task3.py`, `test_m3_task1.py`
- Modify: every moved test file (docstring carries its `R#`)

**Interfaces:**
- Produces: `tests/unit/` (strong isolation), `tests/acceptance/` (weak isolation).

- [ ] **Step 1: Move and re-tag**

`git mv` each file into its tier. Add a module docstring naming the `R#` range it covers, and a one-line `R#` comment above each test. Add `pytestmark = pytest.mark.acceptance` to the moved `test_m1_acceptance.py`.

- [ ] **Step 2: Delete the vacuous tests**

The four `test_m2_task*.py` / `test_m3_task1.py` files assert arithmetic, imports or identity. Their replacements arrive in Tasks 6, 9 and 10. Deleting them is deliberate.

- [ ] **Step 3: Verify the tiers**

Run: `./tasks.sh test-unit`
Expected: PASS — 34 tests (31 moved unit tests plus the 3 fixture-structure tests).
Run: `./tasks.sh test-acceptance`
Expected: PASS — 1 test (`test_m1_acceptance`).

- [ ] **Step 4: Commit**

```bash
git add -A hypergraph-easy-library/tests
git commit -m "test: split unit and acceptance tiers, drop tautological tests"
```

---

### Task 5: Acceptance tier against the real fixture (weak isolation)

**Files:**
- Create: `hypergraph-easy-library/tests/acceptance/conftest.py`
- Create: `hypergraph-easy-library/tests/acceptance/test_open_folder.py`

**Interfaces:**
- Produces: `live_folder` (session copy of the fixture), `fresh_canvas` (loads it per test).
- Consumes: `FIXTURE` from `tests/conftest.py` (Task 3), `load`/`save`.

- [ ] **Step 1: Write the shared fixture copy**

```python
# One copy of the committed fixture for the whole tier; mutations persist.
@pytest.fixture(scope="session")
def live_folder(tmp_path_factory):
    dest = tmp_path_factory.mktemp("acceptance") / "fixture_folder"
    shutil.copytree(FIXTURE, dest, symlinks=True)
    return dest

# Each scenario sees what earlier scenarios saved.
@pytest.fixture
def fresh_canvas(live_folder):
    return load(live_folder)
```

Add `pytestmark = pytest.mark.acceptance` in every acceptance module, and a module docstring saying the tier is ordered and must run whole.

- [ ] **Step 2: Write the failing scenarios**

```python
# R18: the fixture opens as the node set the fixture must show.
def test_open_fixture_shows_its_nodes(fresh_canvas):
    kinds = {e.uri: e.kind for e in fresh_canvas.elements.values()}
    assert kinds["readme.md"] == "file"
    assert kinds["sub_a"] == "box"
    assert ".canvas" not in kinds

# R2: a dot-file arrives hidden, not dropped.
def test_hidden_file_is_present_and_hidden(fresh_canvas):
    assert fresh_canvas.element(".hidden").hidden is True

# R4: two loads of the same folder agree on every id.
def test_ids_are_stable_across_loads(live_folder):
    first = {e.uri: e.id for e in load(live_folder).elements.values()}
    second = {e.uri: e.id for e in load(live_folder).elements.values()}
    assert first == second

# R7: opening sub_a draws its children at the box origin.
def test_opening_sub_a_shows_its_children(fresh_canvas):
    box = fresh_canvas.element("sub_a")
    box.presentation.x, box.presentation.y = 300.0, 400.0
    fresh_canvas.open(box.id)
    uris = {e.uri for e in fresh_canvas.visible().values()}
    assert {"file.md", "file.txt", "file.py", "sub_b"} <= uris
    child = next(e for e in fresh_canvas.visible().values() if e.uri == "file.md")
    assert (child.presentation.x, child.presentation.y) == (300.0, 400.0)
```

- [ ] **Step 3: Run**

Run: `./tasks.sh test-acceptance`
Expected: PASS. If `test_open_fixture…` fails on `.canvas`, the fixture copy accidentally included the sidecar as a node — check `list_entries`.

- [ ] **Step 4: Commit**

```bash
git add hypergraph-easy-library/tests/acceptance
git commit -m "test(acceptance): ordered scenarios on a session copy of the fixture"
```

---

### Task 6: Editor action layer (drag, box, note, save)

**Files:**
- Create: `editor/actions.py`
- Delete: `editor/grouping.py`
- Test: `hypergraph-easy-library/tests/unit/test_actions.py`

**Interfaces:**
- Consumes: `Canvas`, `Element`, `store.save`.
- Produces:
  - `drag(canvas: Canvas, element_id: str, dx: float, dy: float) -> None`
  - `make_box(canvas: Canvas, member_ids: list[str], name: str, x: float, y: float) -> str`
  - `add_note(canvas: Canvas, text: str, x: float, y: float) -> Element`
  - `open_box(canvas: Canvas, box_id: str) -> None`, `close_box(canvas: Canvas, box_id: str) -> None`
  - `save_canvas(canvas: Canvas) -> None`

- [ ] **Step 1: Write the failing tests**

```python
# R21: drag works by id, through the canvas, not on a local variable.
def test_drag_moves_the_element_by_id(tmp_path):
    (tmp_path / "f.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    e = c.element("f.txt")
    e.presentation.x, e.presentation.y = 10.0, 20.0
    drag(c, e.id, 30.0, 40.0)
    assert (c.element("f.txt").presentation.x, c.element("f.txt").presentation.y) == (40.0, 60.0)

# R21: a drag survives save and reload.
def test_drag_persists(tmp_path):
    (tmp_path / "f.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    drag(c, c.element("f.txt").id, 100.0, 200.0)
    save_canvas(c)
    assert load(tmp_path).element("f.txt").presentation.x == 100.0

# R22: a box names its members and is stored with them.
def test_make_box_groups_members(tmp_path):
    ...
    box = c.elements[make_box(c, [c.element("a.txt").id, c.element("b.txt").id], "group", 5.0, 6.0)]
    assert box.kind == "box"
    assert box.members == [c.element("a.txt").id, c.element("b.txt").id]
    assert box.data["name"] == "group"

# R23: a note is created where the cursor is and carries text.
def test_add_note_at_cursor(tmp_path):
    ...
    note = add_note(c, "remember", 12.0, 34.0)
    assert (note.kind, note.data["text"]) == ("note", "remember")
    assert (note.presentation.x, note.presentation.y) == (12.0, 34.0)
```

Plus one open/close test (`R24`): open sub, then close, and the box is closed again.

- [ ] **Step 2: Run to verify failure**

Run: `./tasks.sh test-unit` → FAIL, `ModuleNotFoundError: editor.actions`.

- [ ] **Step 3: Implement `editor/actions.py`**

`drag` looks the element up by id, adds the delta, and raises `KeyError` for an unknown id. `make_box` moves the current `grouping.make_box` body here and rejects fewer than two members with `ValueError("a box needs at least two members")`. `add_note` delegates to `canvas.add_note`. `open_box`/`close_box` delegate to the canvas. `save_canvas` delegates to `store.save`.

- [ ] **Step 4: Run to verify pass**

Run: `./tasks.sh test-unit` → PASS.

- [ ] **Step 5: Commit**

```bash
git add editor/actions.py hypergraph-easy-library/tests/unit/test_actions.py
git rm editor/grouping.py
git commit -m "feat(editor): action layer for drag, box, note, save"
```

---

### Task 7: Default layout

**Files:**
- Modify: `hypergraph-easy-library/src/hypergraph_easy/canvas.py`
- Modify: `hypergraph-easy-library/src/hypergraph_easy/store.py` (apply layout only on a fresh canvas)
- Test: `hypergraph-easy-library/tests/unit/test_layout.py`

**Interfaces:**
- Produces: `apply_default_layout(canvas: Canvas) -> None`.
- Consumes: nothing new.

- [ ] **Step 1: Write the failing tests**

```python
# R20: a dynamic grid, not a fixed column count; files and folder boxes both land.
def test_layout_places_files_and_folder_boxes(tmp_path):
    for name in ("a.txt", "b.txt", "c.txt", "d.txt", "e.txt"):
        (tmp_path / name).write_text("x")
    (tmp_path / "sub1").mkdir()
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    apply_default_layout(c)
    places = {(e.presentation.x, e.presentation.y) for e in c.elements.values()}
    assert len(places) == 6
    assert places == {(50.0, 50.0), (270.0, 50.0), (490.0, 50.0),
                      (50.0, 150.0), (270.0, 150.0), (490.0, 150.0)}

# R20: notes and saved positions are left alone.
def test_layout_skips_free_elements_and_saved_canvases(tmp_path):
    (tmp_path / "f.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note = c.add_note("n", 7.0, 8.0)
    apply_default_layout(c)
    assert (note.presentation.x, note.presentation.y) == (7.0, 8.0)

def test_store_load_does_not_relayout_a_saved_canvas(tmp_path):
    (tmp_path / "f.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    c.element("f.txt").presentation.x = 999.0
    save(c)
    assert load(tmp_path).element("f.txt").presentation.x == 999.0

def test_store_load_lays_out_a_canvas_without_a_sidecar(tmp_path):
    (tmp_path / "f.txt").write_text("x")
    assert load(tmp_path).element("f.txt").presentation.x == 50.0
```

- [ ] **Step 2: Run to verify failure**

Run: `./tasks.sh test-unit` → FAIL, `ImportError: apply_default_layout`.

- [ ] **Step 3: Implement**

In `canvas.py`:

```python
# Arrange the world elements in a square-ish grid; notes and hand-made boxes keep their place.
def apply_default_layout(canvas: Canvas) -> None:
```

Select `canvas.elements` where `kind in ("file", "box")`, `not element.uri.startswith("free:")`, `not element.hidden` (folder boxes are stored as `"box"`, not `"folder"`). Compute `cols = max(1, math.ceil(math.sqrt(count)))`; place at `x = 50 + (i % cols) * 220`, `y = 50 + (i // cols) * 100`, in sorted-uri order. Return early when `count == 0`.

In `store.load`, after `Canvas.build` on the no-sidecar branch, call `apply_default_layout(canvas)` before returning.

- [ ] **Step 4: Run to verify pass**

Run: `./tasks.sh test-unit` → PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/hypergraph_easy/canvas.py hypergraph-easy-library/src/hypergraph_easy/store.py hypergraph-easy-library/tests/unit/test_layout.py
git commit -m "feat(canvas): dynamic default layout for fresh canvases"
```

---

### Task 8: GUI entry point

**Files:**
- Create: `editor/__main__.py`
- Create: `editor/entry.py`
- Test: `hypergraph-easy-library/tests/unit/test_entry.py`

**Interfaces:**
- Produces: `resolve_folder(cli_arg: str | None, env: dict, cwd: Path) -> Path`.
- Consumes: `editor.window.open_canvas`.

- [ ] **Step 1: Write the failing tests**

```python
# R19: the CLI argument wins over everything.
def test_cli_argument_wins(tmp_path, monkeypatch):
    here = tmp_path / "here"; here.mkdir()
    assert resolve_folder(str(tmp_path / "chosen"), {"PROJECT_FOLDER": str(here)}, here) == tmp_path / "chosen"

# R19: PROJECT_FOLDER is used when the CLI is empty.
def test_env_var_second(tmp_path):
    here = tmp_path / "here"; here.mkdir()
    assert resolve_folder(None, {"PROJECT_FOLDER": str(tmp_path / "env")}, here) == tmp_path / "env"

# R19: a .env file in cwd is third, and tolerates quotes, comments and blanks.
def test_dotenv_third(tmp_path):
    (tmp_path / ".env").write_text('# comment\nPROJECT_FOLDER="%s"\n\n' % (tmp_path / "dotenv"))
    assert resolve_folder(None, {}, tmp_path) == tmp_path / "dotenv"

# R19: with nothing given, the working directory is the canvas.
def test_cwd_last(tmp_path):
    assert resolve_folder(None, {}, tmp_path) == tmp_path
```

- [ ] **Step 2: Run to verify failure**

Run: `./tasks.sh test-unit` → FAIL, `ModuleNotFoundError: editor.entry`.

- [ ] **Step 3: Implement `editor/entry.py` and `editor/__main__.py`**

`resolve_folder` checks, in order: `cli_arg`; `env["PROJECT_FOLDER"]`; `PROJECT_FOLDER=` in `<cwd>/.env` (strip whitespace, skip `#` and blank lines, split on the first `=`, strip matching quotes); else `cwd`. Return a `Path` (not resolved, so tests stay exact).

`__main__.py` calls `resolve_folder(sys.argv[1] if len(sys.argv) > 1 else None, os.environ, Path.cwd())`, creates the DearPyGUI context, calls `open_canvas(folder)`, and runs the viewport. Wrap the viewport run in `if __name__ == "__main__"`.

- [ ] **Step 4: Run to verify pass**

Run: `./tasks.sh test-unit` → PASS.
Run: `python -m editor --help` in the venv → exits cleanly with a usage line (add `--help` handling: print usage and return).

- [ ] **Step 5: Commit**

```bash
git add editor/__main__.py editor/entry.py hypergraph-easy-library/tests/unit/test_entry.py
git commit -m "feat(editor): entry point with CLI > env > .env > cwd"
```

---

### Task 9: Acceptance tier for the editor session (weak isolation)

**Files:**
- Create: `hypergraph-easy-library/tests/acceptance/test_editor_session.py`

**Interfaces:**
- Consumes: `live_folder`, `editor.actions.drag/add_note/make_box/open_box/close_box/save_canvas`, `load`.

- [ ] **Step 1: Write the ordered scenarios**

Module docstring: "Ordered by design. Scenario 2 asserts what scenario 1 saved; run the whole file."

```python
# R21: scenario 1 — drag readme, save; the next scenario reloads the same folder.
def test_1_drag_and_save(live_folder):
    c = load(live_folder)
    drag(c, c.element("readme.md").id, 120.0, 80.0)
    save_canvas(c)

# R21: scenario 2 — the saved position is still there on a fresh load.
def test_2_drag_persisted(live_folder):
    assert load(live_folder).element("readme.md").presentation.x == 120.0

# R23: a note at the cursor survives a save.
def test_3_note_persists(live_folder):
    c = load(live_folder)
    note = add_note(c, "fixture note", 500.0, 500.0)
    save_canvas(c)
    again = load(live_folder)
    assert again.element(note.id).data["text"] == "fixture note"

# R22: a box around two fixture nodes survives a save.
def test_4_box_persists(live_folder):
    c = load(live_folder)
    ids = [c.element("readme.md").id, c.element("run.sh").id]
    box_id = make_box(c, ids, "group", 50.0, 50.0)
    save_canvas(c)
    assert load(live_folder).elements[box_id].members == ids

# R24: opening then closing sub_a leaves it closed after reload.
def test_5_open_close_persists(live_folder):
    c = load(live_folder)
    open_box(c, c.element("sub_a").id)
    close_box(c, c.element("sub_a").id)
    save_canvas(c)
    assert load(live_folder).element("sub_a").box["representation"] == "closed"
```

- [ ] **Step 2: Run the whole tier**

Run: `./tasks.sh test-acceptance`
Expected: PASS. Then prove the weak isolation on purpose: run only `test_2_drag_persisted` and expect FAIL (`0.0 != 120.0`). Document that in the module docstring.

- [ ] **Step 3: Commit**

```bash
git add hypergraph-easy-library/tests/acceptance/test_editor_session.py
git commit -m "test(acceptance): ordered editor session scenarios"
```

---

### Task 10: M3 semantics — apply(op) and merge

**Files:**
- Modify: `hypergraph-easy-library/src/hypergraph_easy/merge.py`
- Test: `hypergraph-easy-library/tests/unit/test_merge.py`

**Interfaces:**
- Produces:
  - `apply(document: dict, op: dict) -> dict` (returns the same op, after mutating the document)
  - `merge(a: dict, b: dict) -> dict`
- Document shape: `{"elements": {id: record}, "_meta": {"<id>.<field>": {"clock": int, "actor": str}}, "_tombstones": [id]}`.

- [ ] **Step 1: Write the failing tests**

```python
# R25: set writes a dot-path and records who wrote it, when.
def test_apply_set_records_clock_and_actor():
    doc = {"elements": {"e1": {"presentation": {"x": 0.0}}}}
    op = {"op": "set", "id": "e1", "field": "presentation.x", "value": 42.0, "actor": "u1", "clock": 3}
    assert apply(doc, op) is op
    assert doc["elements"]["e1"]["presentation"]["x"] == 42.0
    assert doc["_meta"]["e1.presentation.x"] == {"clock": 3, "actor": "u1"}

# R25: every malformed op is rejected, not silently ignored.
@pytest.mark.parametrize("op", [
    {"op": "move", "id": "e1", "field": "x", "value": 1, "actor": "a", "clock": 1},
    {"op": "set", "id": "e1", "field": "x", "value": 1, "actor": "a", "clock": "1"},
    {"op": "set", "id": "e1", "field": "x", "value": 1, "actor": 7, "clock": 1},
    {"op": "set", "id": "e1", "value": 1, "actor": "a", "clock": 1},
])
def test_apply_rejects_malformed_ops(op):
    with pytest.raises((KeyError, TypeError, ValueError)):
        apply({"elements": {}}, op)

# R26: the higher clock wins, whichever side of the merge it sits on.
def test_merge_higher_clock_wins_both_ways():
    old = {"elements": {"e1": {"x": 1}}, "_meta": {"e1.x": {"clock": 4, "actor": "a"}}}
    new = {"elements": {"e1": {"x": 2}}, "_meta": {"e1.x": {"clock": 5, "actor": "a"}}}
    assert merge(old, new)["elements"]["e1"]["x"] == 2
    assert merge(new, old)["elements"]["e1"]["x"] == 2

# R26: equal clocks break the tie by actor, deterministically.
def test_merge_equal_clock_breaks_by_actor():
    a = {"elements": {"e1": {"x": 1}}, "_meta": {"e1.x": {"clock": 5, "actor": "alice"}}}
    b = {"elements": {"e1": {"x": 2}}, "_meta": {"e1.x": {"clock": 5, "actor": "bob"}}}
    assert merge(a, b)["elements"]["e1"]["x"] == 2
    assert merge(b, a)["elements"]["e1"]["x"] == 2

# R27: a tombstone deletes the element in both directions and is kept.
def test_merge_tombstone_deletes():
    live = {"elements": {"e1": {"x": 1}}, "_tombstones": []}
    dead = {"elements": {}, "_tombstones": ["e1"]}
    for merged in (merge(live, dead), merge(dead, live)):
        assert "e1" not in merged["elements"]
        assert "e1" in merged["_tombstones"]

# R28: unknown top-level keys survive, and members are a deduped union.
def test_merge_keeps_unknown_keys_and_unions_members():
    a = {"elements": {"e1": {"members": ["a", "b"]}}, "from_the_future": {"kept": True}}
    b = {"elements": {"e1": {"members": ["b", "c"]}}, "another_unknown": 1}
    merged = merge(a, b)
    assert merged["from_the_future"] == {"kept": True}
    assert merged["another_unknown"] == 1
    assert merged["elements"]["e1"]["members"] == ["a", "b", "c"]
```

- [ ] **Step 2: Run to verify failure**

Run: `./tasks.sh test-unit` → FAIL (current `apply` takes one argument).

- [ ] **Step 3: Implement**

`apply` validates: `op` is a dict; `op["op"]` in `{"set","add","remove","delete"}`; `id` is a non-empty `str`; `field` is a non-empty `str` for `set`/`add`/`remove`; `value` present for `set`/`add`; `clock` is an `int` (reject `bool`); `actor` is a non-empty `str`. Then mutate `document["elements"][id]` along the dot-path (`set`, list append-if-absent for `add`, remove-if-present for `remove`, add id to `_tombstones` and drop the element for `delete`), record `document["_meta"][f"{id}.{field}"]`, and return `op`.

`merge` deep-copies `a`, drops every id named in either `_tombstones`, unions `_tombstones`, and per field picks the side with the greater `(_meta[field]["clock"], _meta[field]["actor"])`; with no meta, `b` wins. Lists union with dedupe, preserving `a` order then new `b` items. Unknown top-level keys survive.

Note in the module docstring: membership removal is represented by an element tombstone in this pass; wiring every canvas write through `apply` is the next M3 task.

- [ ] **Step 4: Run to verify pass**

Run: `./tasks.sh test-unit` → PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/hypergraph_easy/merge.py hypergraph-easy-library/tests/unit/test_merge.py
git commit -m "feat(merge): clock-ordered apply and merge with tombstones"
```

---

### Task 11: Testing discipline and the manual checklist

**Files:**
- Modify: `AGENTS.md`
- Create: `MANUAL_TESTS.md`

**Interfaces:**
- Consumes: the Gherkin block in `IMPLEMENTATION_PLAN.md:106-219`.

- [ ] **Step 1: Add the testing rules to `AGENTS.md`**

A short section: two tiers and what each is for; acceptance tests are ordered and must run whole; every test names its `R#`; no tautologies; UI behaviour belongs in `editor/actions.py`, not in a display test; `./tasks.sh test` is the gate before any commit.

- [ ] **Step 2: Write `MANUAL_TESTS.md`**

Copy the Gherkin scenarios that need a real window (open by CLI/env/.env, drag with the mouse, right-click note, toolbar box, double-click box). This file is the human's own manual checklist — automating these is out of scope. Each scenario gets a "Checked on <date> / result" line left blank.

- [ ] **Step 3: Run the full suite one last time**

Run: `./tasks.sh test`
Expected: unit + acceptance all pass; count printed.

- [ ] **Step 4: Commit**

```bash
git add AGENTS.md MANUAL_TESTS.md
git commit -m "docs: testing discipline and manual Gherkin checklist"
```

---

## Self-Review

**Spec coverage:** R1–R28 each appear in a task: R1–R17 keep their M1 unit tests (Task 4) with fixture acceptance in Task 5; R18 Task 3/5; R19 Task 8; R20 Task 7; R21–R24 Tasks 6 and 9; R25–R28 Task 10. The plan's own phases (entry point, layout, notes, manual doc, AGENTS rules) are Tasks 7, 8, 11.

**Step scan:** every test step names assertions; every implementation step names the exact signature and the values the spec fixes (grid 220×100 at 50,50; timeouts none; tie-break lexicographic).

**Type consistency:** `apply(document, op)` is used only as defined; `drag`/`make_box`/`add_note` signatures match across Tasks 6 and 9; `live_folder`/`fresh_canvas` names match.

**Review Focus:** items 1–5 map to Tasks 3, 7, 2, 8, 9 respectively.

**Proportion:** the plan is longer than the spec, but each task is one test cycle plus one implementation; no task body transcribes an algorithm the signature and tests already fix, except the merge rules, which the spec only names.
