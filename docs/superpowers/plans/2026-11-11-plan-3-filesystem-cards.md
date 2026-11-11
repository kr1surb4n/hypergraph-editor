# Plan 3 (Filesystem Cards / Path-Name) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show an opened folder’s direct files and subfolders as read-only Path/name cards in the drawlist shell, merged with persisted view state and durable virtual notes, with no filesystem mutations.

**Architecture:** Extend the existing `workspace_shell_dpg` thin slice (scene/persistence/representations/menu/adapter) on top of `workspace_core`. Add `source_path`-aware file-backed cards and a Path/name representation; build the startup scene by merging the current directory listing (read-only, via `hypergraph_easy.listing.list_entries` semantics) with saved view state from `.canvas/shell_canvas.json` and persisted virtual notes. All committed placement/representation changes continue to flow through `workspace_core.Dispatcher`; filesystem remains read-only.

**Tech Stack:** Python 3.13, `workspace_core`, `workspace_shell_dpg`, `hypergraph_easy.listing` (pure), DearPyGUI 2.3.1 (adapter only), pytest, dataclasses/json/pathlib.

**Spec:** `docs/superpowers/specs/2026-11-11-plan-3-filesystem-cards-design.md` (approved 2026-11-11), `docs/superpowers/specs/redesign/step-03-representation-system.md`, with context from `docs/superpowers/specs/2026-11-10-plan-3-representation-foundation-design.md`.

## Global Constraints

- **Branch/main:** work on `secondary-main`; do not merge into `main` until redesign work is ready.
- **Base:** build on existing `workspace_core` and `workspace_shell_dpg` (Plan 3 thin foundation at `ea7ea9b` lineage). Do not reimplement foundations.
- **Filesystem read-only:** no create, rename, move, copy, delete, or content edits to real files/folders; listing is read-only and does not follow symlinks or include special entries/`.canvas`.
- **No `node_editor` / no legacy UI coupling:** `workspace_shell_dpg` must not use DPG node-editor APIs or depend on legacy `editor/`/`hypergraph_easy` UI behavior. Reuse of pure library helpers (e.g. `hypergraph_easy.listing`) is allowed where read-only and non-UI.
- **One mutation path:** committed representation/placement/view-state changes go through `workspace_core.Dispatcher` commands/policy checks; handlers do not directly mutate committed state except transient preview.
- **Durable vs ephemeral:** virtual notes remain durable and persisted in `.canvas`; file-backed cards persist *view state* (position/representation) in `.canvas`; ephemeral objects are never persisted. Missing filesystem entries are omitted from view without filesystem mutation.
- **Toolkit-neutral/pure boundaries:** representation/menu/scene/persistence/listing-merge logic stay pure (no `dearpygui` import). DPG adapter renders and wires input only.
- **Persistence safety:** `.canvas/shell_canvas.json` remains versioned and written atomically (temp in sidecar + `os.replace`); extend format compatibly so existing saved virtual notes are not lost.
- **TDD and quality:** unit tests for pure logic (mapping, merge/overlay, persistence, representation resolution); run targeted tests during tasks and run `./tasks.sh test` before finishing. Add plain-English comments above functions and non-obvious steps per repo rules.

## Review Focus

- **Filesystem never mutated:** opening/listing/saving view state/inspect performs no file or folder create/rename/move/copy/delete/write; saving writes only `.canvas/shell_canvas.json`.
- **Merge correctness:** current directory listing is source of truth for file-backed existence; saved view state restores position/representation for matching `source_path` entries; new entries get auto-layout; missing-on-disk entries omitted; durable virtual notes preserved; no duplicates by placement/source identity.
- **Durable vs ephemeral and backward compatibility:** file-backed view records and virtual notes round-trip correctly; ephemeral never serialized; loading older v1 sidecars (existing virtual notes) still works.
- **Command/dispatcher boundary and coupling:** move/represent-as remain view-local commands via `Dispatcher`; no `node_editor`, no DPG imports in pure modules.

---

## File Structure

- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/scene.py` — extend `SceneCard` with `source_path` (filesystem-backed identity, relative to opened folder) and helpers as needed.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/persistence.py` — versioned save/load supporting file-backed view records and backward-compatible load of v1 virtual-note cards.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py` — add Path/name spec and register it; set defaults for file/folder-backed objects.
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/folder_scene.py` — pure helpers to map listed entries to file-backed cards, auto-layout new cards, and merge listing + saved view state + virtual notes into a `Scene`.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py` — build startup scene from folder listing/merge, persist view state for file-backed cards, and show source path in Inspect for file-backed cards.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/__init__.py` (optional, minimal exports if valuable).
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py` (extend)
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py` (extend)
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py` (extend)
- Create: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_folder_scene.py` — listing-map/merge/auto-layout tests.
- Modify: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_import.py` (if new pure module added)

### Task 1: SceneCard and persistence support file-backed view records (backward-compatible)

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/scene.py`
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/persistence.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py`

**Interfaces:**
- Consumes: existing `SceneCard`, `Scene`, `save_shell_canvas(folder, scene)`, `load_shell_canvas(folder) -> Scene`.
- Produces: `SceneCard` gains `source_path: str | None = None` (relative path for filesystem-backed cards; `None` for virtual notes/canvas-local cards). Persistence serializes `source_path` when present (and/or for all durable records) and restores it; `load_shell_canvas` accepts version 1 documents (existing virtual-note saves) and the new version, defaulting missing `source_path` to `None`. Ephemeral records are never written/restored. Existing virtual-note persistence tests remain valid.

- [ ] **Step 1: Write the failing tests**

```python
from pathlib import Path

from workspace_shell_dpg.persistence import load_shell_canvas, save_shell_canvas
from workspace_shell_dpg.scene import Scene, SceneCard


def test_file_backed_card_round_trips_source_path(tmp_path: Path):
    scene = Scene(cards=[
        SceneCard("fs:notes.txt", 10, 20, 160, 80, label="notes.txt", kind="file", representation_id="path_name", source_path="notes.txt"),
    ])
    save_shell_canvas(tmp_path, scene)
    loaded = load_shell_canvas(tmp_path)
    c = loaded.cards[0]
    assert c.placement_id == "fs:notes.txt" and c.source_path == "notes.txt" and c.kind == "file"


def test_loads_version_1_virtual_note_without_source_path(tmp_path: Path):
    sidecar = tmp_path / ".canvas"
    sidecar.mkdir()
    (sidecar / "shell_canvas.json").write_text(
        '{"cards":[{"h":80,"kind":"note","label":"Note","note_text":"hi","placement_id":"n1","representation_id":"virtual_note","w":160,"x":1,"y":2}],"version":1}\n',
        encoding="utf-8",
    )
    loaded = load_shell_canvas(tmp_path)
    assert loaded.cards[0].source_path is None and loaded.cards[0].note_text == "hi"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_scene.py tests/unit/test_workspace_shell_dpg_persistence.py -v`  
Expected: FAIL (missing `source_path` field/version handling).

- [ ] **Step 3: Implement minimal scene/persistence support**

Add `source_path` to `SceneCard` (default `None`). Update `_card_to_dict`/`_card_from_dict` to include/restore `source_path`. Bump/write the new document version and accept version 1 on load for backward compatibility. Keep atomic writes and ephemeral exclusion unchanged. Add plain-English comments.

- [ ] **Step 4: Run tests to verify they pass**

Run same command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/scene.py hypergraph-easy-library/src/workspace_shell_dpg/persistence.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py
git commit -m "feat(workspace-shell-dpg): persist file-backed card view state"
```

### Task 2: Path/name representation for filesystem-backed cards

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py`

**Interfaces:**
- Consumes: `workspace_core.representations.RepresentationSpec`, `RepresentationRegistry`, `SceneCard` fields (`source_path`, `kind`).
- Produces: `PATH_NAME_SPEC` (e.g. id `"path_name"`, label `"Path/name"`, applicable to file-backed entries such as cards with `source_path`/file-or-folder kind, `view_kind` hint like `"path_name"`), registered in `default_registry()`; context/default mapping so file-backed file/folder cards resolve to Path/name by default while virtual notes still resolve to `virtual_note` and fallback remains available.

- [ ] **Step 1: Write the failing representation tests**

```python
from workspace_shell_dpg.representation_defaults import default_registry
from workspace_shell_dpg.scene import SceneCard


def test_default_registry_resolves_path_name_for_file_backed_cards():
    registry = default_registry()
    file_card = SceneCard("fs:a.txt", 0, 0, 160, 80, label="a.txt", kind="file", source_path="a.txt")
    folder_card = SceneCard("fs:docs", 0, 0, 160, 80, label="docs", kind="folder", source_path="docs")
    assert registry.resolve_default(file_card).id == "path_name"
    assert registry.resolve_default(folder_card).id == "path_name"
    note = SceneCard("n1", 0, 0, 160, 80, label="Note", kind="note", representation_id="virtual_note")
    assert registry.resolve_default(note).id == "virtual_note"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_representations.py -v`  
Expected: FAIL.

- [ ] **Step 3: Implement Path/name spec and registration**

Define and register `PATH_NAME_SPEC` and set context defaults so file and folder kinds (file-backed) resolve to path/name; ensure virtual note behavior is unchanged and fallback still applies broadly. Add plain-English comments.

- [ ] **Step 4: Run tests to verify they pass**

Run same command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py
git commit -m "feat(workspace-shell-dpg): add path/name representation for filesystem cards"
```

### Task 3: Folder listing merge and auto-layout (pure)

**Files:**
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/folder_scene.py`
- Create: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_folder_scene.py`
- Modify: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_import.py` (include `folder_scene` in pure-module/no-DPG import checks)

**Interfaces:**
- Consumes: `hypergraph_easy.listing.list_entries(folder)` (or equivalent) for direct, read-only entries (skip `.canvas`, no symlinks, no special files, sorted, hidden flagged); `Scene`/`SceneCard`; saved `Scene` from `load_shell_canvas`.
- Produces: pure functions (names/signatures to be stable for callers) such as `build_folder_scene(folder: Path, saved: Scene) -> Scene` (or composed helpers) that:
  - list visible non-hidden direct entries (hidden dotfiles excluded by default this slice),
  - create file-backed cards with stable ids derived from relative `source_path` (e.g. `fs:{source_path}`), `kind` `"file"`/`"folder"`, label=name, default representation `"path_name"`,
  - **auto-layout** only entries not present in saved view state (simple deterministic grid positions/sizes),
  - **overlay** saved position/size/`representation_id`/label for matching file-backed cards (same `source_path`/id),
  - **omit** file-backed entries missing from current listing,
  - **preserve** persisted durable virtual notes from `saved` (no duplicates),
  - never touch the filesystem.

- [ ] **Step 1: Write the failing merge/auto-layout tests**

```python
from pathlib import Path

from workspace_shell_dpg.folder_scene import build_folder_scene
from workspace_shell_dpg.scene import Scene, SceneCard


def test_build_folder_scene_lists_files_and_restores_saved_view(tmp_path: Path):
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    saved = Scene(cards=[
        SceneCard("fs:a.txt", 300, 400, 160, 80, label="a.txt", kind="file", representation_id="fallback", source_path="a.txt"),
        SceneCard("n1", 5, 6, 160, 80, label="Note", kind="note", representation_id="virtual_note", note_text="hi"),
    ])
    scene = build_folder_scene(tmp_path, saved)
    ids = {c.placement_id for c in scene.cards}
    assert "fs:a.txt" in ids and "fs:docs" in ids and "n1" in ids
    a = scene.card_by_id("fs:a.txt")
    assert (a.x, a.y, a.representation_id) == (300, 400, "fallback")


def test_build_folder_scene_omits_missing_files_keeps_virtual_notes(tmp_path: Path):
    (tmp_path / "keep.txt").write_text("k", encoding="utf-8")
    saved = Scene(cards=[
        SceneCard("fs:gone.txt", 1, 2, 160, 80, label="gone.txt", kind="file", source_path="gone.txt"),
        SceneCard("n1", 5, 6, 160, 80, label="Note", kind="note", representation_id="virtual_note"),
    ])
    scene = build_folder_scene(tmp_path, saved)
    ids = {c.placement_id for c in scene.cards}
    assert "fs:gone.txt" not in ids and "n1" in ids and "fs:keep.txt" in ids
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_folder_scene.py -v`  
Expected: FAIL.

- [ ] **Step 3: Implement listing, auto-layout, and merge**

Implement `build_folder_scene` (and small helpers if needed) using read-only listing, deterministic grid auto-layout for new cards, overlay of saved view state by source path/id, omission of missing file-backed cards, and preservation of durable virtual notes without duplicates. Exclude hidden entries by default. Add plain-English comments. Do not mutate the filesystem.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_folder_scene.py tests/unit/test_workspace_shell_dpg_import.py -v`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/folder_scene.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_folder_scene.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_import.py
git commit -m "feat(workspace-shell-dpg): merge folder listing with saved view state"
```

### Task 4: Wire adapter startup, inspect, and persistence for folder scenes

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py`
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/__init__.py` (optional minimal exports)
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py` (extend if needed)
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_folder_scene.py` (extend if needed)

**Interfaces:**
- Consumes: `build_folder_scene`, `load_shell_canvas`, `save_shell_canvas`, `default_registry`, `Dispatcher`/`SceneState`, existing menu/render handlers.
- Produces: `initial_scene(folder)` (and/or startup path) builds the scene from the opened folder via `build_folder_scene(folder, load_shell_canvas(folder))` so real filesystem cards appear with restored view state and virtual notes; committed move/representation changes persist the full durable scene view state (including file-backed cards) to `.canvas/shell_canvas.json`; Inspect displays `source_path`/name and kind for file-backed cards (read-only). No filesystem mutations.

- [ ] **Step 1: Write/extend failing tests for inspect-relevant data or scene build contract if pure**

Add a unit test asserting file-backed cards built by `build_folder_scene` carry expected `source_path`/`kind`/default `path_name` representation (extending `test_workspace_shell_dpg_folder_scene.py`) if not already covered.

```python
def test_build_folder_scene_sets_path_name_defaults_for_entries(tmp_path: Path):
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    scene = build_folder_scene(tmp_path, Scene())
    card = scene.card_by_id("fs:a.txt")
    assert card.source_path == "a.txt" and card.kind == "file" and card.representation_id == "path_name"
```

- [ ] **Step 2: Run tests to verify state (fail or pass as appropriate) and implement wiring**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_folder_scene.py tests/unit/test_workspace_shell_dpg_persistence.py tests/unit/test_workspace_shell_dpg_representations.py -v`  
Update `adapter_dpg.py` `initial_scene`/startup to use `build_folder_scene` with loaded saved scene; include `source_path` (and clear name/kind) in the Inspect window for file-backed cards; ensure `persist_now`/`save_shell_canvas` saves durable file-backed view state. Keep DPG thin and read-only.

- [ ] **Step 3: Run focused and full pure tests**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_folder_scene.py tests/unit/test_workspace_shell_dpg_persistence.py tests/unit/test_workspace_shell_dpg_representations.py tests/unit/test_workspace_shell_dpg_scene.py tests/unit/test_workspace_shell_dpg_import.py -v`  
Expected: PASS.

- [ ] **Step 4: Manual smoke (if display available)**

Run: `cd hypergraph-easy-library && ../.venv/bin/python -m workspace_shell_dpg [folder]`  
Verify: real files/folders appear as Path/name cards; select/drag/Represent as/Inspect work; positions/representation persist across restart in `.canvas/shell_canvas.json`; virtual notes still persist; no filesystem changes occur. Record manual/headless-limited status.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg
git commit -m "feat(workspace-shell-dpg): show folder entries as path/name cards"
```

### Task 5: Verification and handoff

**Files:**
- Modify: tests/docs as needed for verification only (no scope creep)
- Test: full suite

**Interfaces:**
- Produces: verified slice ready for follow-on representations (text/image/properties) and later steps.

- [ ] **Step 1: Run full suite and boundary checks**

Run: `./tasks.sh test` from repo root.  
Run: `rg -n "node_editor|get_selected_nodes|add_node\\(|mvNode" hypergraph-easy-library/src/workspace_shell_dpg` (expect none) and confirm pure modules do not import `dearpygui`.

- [ ] **Step 2: Commit any final verification-only adjustments**

```bash
git add -A
git commit -m "chore(workspace-shell-dpg): verify filesystem cards slice"
```
(Only if there are legitimate verification adjustments; otherwise skip.)

## Self-Review Notes (planner)

- **Spec coverage:** load/list direct folder entries as read-only cards, Path/name default with Fallback via Represent as, persisted view state in sidecar with merge (restore matching, auto-layout new, omit missing), virtual notes preserved, Inspect shows file-backed info, no filesystem mutations. Covered by Tasks 1–4.
- **Backward compatibility:** Task 1 requires accepting v1 sidecars so existing virtual notes load. Persistence remains atomic and namespaced (`shell_canvas.json`).
- **Coupling:** reuses `hypergraph_easy.listing` (pure library, read-only) rather than editor/UI; `folder_scene.py` stays pure/no DPG.
- **Determinism:** stable ids from relative `source_path` and deterministic auto-layout; no duplicate cards for same source.
- **Out of scope respected:** no content/image/properties representations, no file ops, no hidden toggle UI, no portal rendering.