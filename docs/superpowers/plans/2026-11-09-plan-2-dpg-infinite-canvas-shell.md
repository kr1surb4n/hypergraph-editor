# Plan 2 — DPG Drawlist Infinite Canvas Shell Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a minimal DearPyGUI drawlist-based infinite canvas shell (no `node_editor`) in a new package that coexists with the legacy editor, using `workspace_core` for command dispatch and proving pan/zoom, world/screen transforms, rendering, hit-testing/selection, and drag-to-move as view-local commands.

**Architecture:** Strangler redesign Plan 2 (Slice A foundation). Add a new UI shell package `workspace_shell_dpg` under `hypergraph-easy-library/src/workspace_shell_dpg/` (separate from legacy `editor/`). Keep core logic UI-free and testable: camera/transform, scene/render model, hit-test/selection, and gesture interpretation live in small modules with unit tests; DearPyGUI adapter modules own `drawlist`, handlers, and widget overlays. All state mutations flow through `workspace_core.Dispatcher` commands (`CommandScope.VIEW_LOCAL` for layout/selection/view changes where appropriate). Legacy `editor/window.py` remains untouched.

**Tech Stack:** Python 3.13, `workspace_core` (Plan 1), DearPyGUI 2.3.1, pytest, dataclasses/typing/math.

**Spec:** `docs/superpowers/specs/redesign/00-overview.md`, `step-02-command-control.md`, `step-04-canvas-overlay-model.md`, `step-05-infinite-canvas-renderer.md`, `step-07-feature-slices.md` (Slice A), `checklists.md`; `docs/superpowers/plans/2026-11-09-plan-1-foundation-core-command-seam.md` (interfaces produced). Approved redesign docs; Plan 2 requested by project owner (2026-11-09).

## Global Constraints

- **Base on Plan 1:** implement on a branch/worktree that includes Plan 1 `workspace_core` (`sync/feat/plan1-workspace-core-foundation` / commit lineage from `ba4cfa0`/`8bbd533` or merged equivalent). Do not reimplement `workspace_core` contracts.
- **No `node_editor`:** the new shell must not use `dpg.node_editor`, `dpg.node`, `dpg.node_attribute`, `get_selected_nodes`, or node themes/link APIs. Use `drawlist`/draw primitives, mouse handlers, and ordinary widgets/overlays as needed.
- **Legacy coexistence:** do not modify legacy `hypergraph_easy` or `editor/window.py` behavior except optional, isolated integration hooks added only if explicitly required and tested; prefer a parallel entry point/module.
- **One mutation path:** layout/placement moves, selection changes that are persisted as state (if modeled), and view operations that mutate app state must go through `workspace_core.Dispatcher` commands/policies where modeled. DPG callbacks translate gestures into commands; they do not directly mutate core placement state except transient preview state owned by the view.
- **TDD for pure logic:** camera math, world/screen transforms, hit-testing, z-order/selection rules, and gesture→command mapping must have unit tests. DPG rendering/real input loop tests are limited by environment; provide a small smoke/manual verification script and keep DPG-dependent code thin.
- **DearPyGUI 2.3.1 reality:** `--headless` rendering is not supported/reliable in this project context; do not require headless frame rendering in automated tests. GUI smoke tests/manual runs are acceptable and must be documented.
- **Scope discipline (Slice A minimal):** prove infinite canvas shell basics — pan/zoom, render simple cards/placements, hit-test/select, drag move via dispatcher, minimal context-menu placeholder/hook. Defer rich representations (image/EXIF/code), portal rendering internals beyond a placeholder hook if needed, full file operations, and named-relation UI.
- **Performance sanity:** redraw on state change/coalesced interaction; avoid per-frame allocations that make interaction obviously laggy in normal use. No premature optimization.
- Run targeted tests during tasks; before finishing run `./tasks.sh test-unit` (or agreed equivalent) and report impact. Known fragility: `test_workspace_core_import_has_no_dpg_or_legacy_side_effects` should remain robust (already hardened in Plan 1 lineage).

## Review Focus

- **No `node_editor` leakage:** new shell code and imports contain no DPG node-editor APIs; functionality is implemented via drawlist/handlers.
- **Transform correctness:** world↔screen mapping is consistent for pan and zoom (hit-testing, drag deltas, rendering positions use the same camera contract).
- **Command boundary:** a completed drag move dispatches a view-local command through `Dispatcher` (not direct persistent mutation of core state in the DPG handler), and failed policy/application does not corrupt view state.
- **Transient vs committed state:** pointer-move preview is view-local/transient; command/history commit happens at gesture end (or clearly defined rule), avoiding history spam.
- **Legacy safety:** importing/running the new shell path does not require or break legacy `editor`; automated unit tests do not require a live display.

---

## File Structure

Create a new, focused shell package and keep DPG dependencies at the edge:

- Create: `hypergraph-easy-library/src/workspace_shell_dpg/__init__.py` — package marker/exports.
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/camera.py` — pure camera/transform math (pan, zoom, world↔screen, clamping).
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/scene.py` — UI-free scene/view state (placements/cards to render, selection, transient drag preview), independent of DPG item tags.
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/hittest.py` — pure hit-testing/z-order/selection helpers over scene/camera data.
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/gestures.py` — pure gesture interpretation helpers mapping pointer events/deltas to intents/commands (view-local move commit).
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py` — DearPyGUI adapter: create drawlist/handlers, render scene, route input to gestures, dispatch commands, manage overlays/menus. Thin as possible.
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/__main__.py` or `demo_canvas.py` — minimal manual smoke entry point (documented, not a required CI test).
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_camera.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_hittest.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_gestures.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py` (if scene logic warrants; otherwise fold into others)
- Modify only if necessary: packaging/test config/docs for new package discovery; prefer no changes.

### Task 1: Scaffold `workspace_shell_dpg` package (no DPG import in pure modules)

**Files:**
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/__init__.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_import.py`

**Interfaces:**
- Consumes: Plan 1 `workspace_core` package available on path.
- Produces: importable `workspace_shell_dpg` package; pure submodules must not import `dearpygui` at module import time.

- [ ] **Step 1: Write failing import-boundary test**

```python
import importlib
import sys


def test_pure_shell_modules_do_not_import_dearpygui():
    for name in ["workspace_shell_dpg", "workspace_shell_dpg.camera"]:
        if name in sys.modules:
            del sys.modules[name]
    importlib.import_module("workspace_shell_dpg.camera")
    assert "dearpygui" not in sys.modules
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_import.py -v`  
Expected: FAIL (module missing).

- [ ] **Step 3: Implement minimal package/camera stubs**

Create package `__init__` and `camera.py` with plain-English comments and no `dearpygui` import.

- [ ] **Step 4: Run test to verify it passes**

Run same command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/__init__.py hypergraph-easy-library/src/workspace_shell_dpg/camera.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_import.py
git commit -m "feat(workspace-shell-dpg): scaffold drawlist shell package"
```

### Task 2: Camera and world/screen transforms

**Files:**
- Create/Modify: `hypergraph-easy-library/src/workspace_shell_dpg/camera.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_camera.py`

**Interfaces:**
- Produces: `Camera` (or equivalent) with `pan_x`, `pan_y`, `zoom`; `world_to_screen(x,y) -> (sx,sy)`, `screen_to_world(sx,sy) -> (wx,wy)`, zoom clamp helpers as needed. No DPG.

- [ ] **Step 1: Write failing transform tests**

```python
from workspace_shell_dpg.camera import Camera


def test_world_screen_round_trip_at_zoom():
    cam = Camera(pan_x=10, pan_y=-5, zoom=2.0)
    sx, sy = cam.world_to_screen(20, 30)
    wx, wy = cam.screen_to_world(sx, sy)
    assert (round(wx, 6), round(wy, 6)) == (20, 30)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_camera.py -v`  
Expected: FAIL.

- [ ] **Step 3: Implement minimal camera math**

Implement consistent transform contract (document origin convention). Keep pure and deterministic.

- [ ] **Step 4: Run test to verify it passes**

Run same command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/camera.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_camera.py
git commit -m "feat(workspace-shell-dpg): add camera world/screen transforms"
```

### Task 3: Scene/view state and render model (UI-free)

**Files:**
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/scene.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py`

**Interfaces:**
- Consumes: `workspace_core` placement/presentation concepts where useful (or simple local records mapped to core IDs).
- Produces: scene records for renderable cards/placements (id/placement id, world bounds/pos/size, label/kind placeholder, selection flag) and transient drag preview state. No DPG item tags.

- [ ] **Step 1: Write failing scene tests**

Test that a scene can hold placements/bounds and apply transient preview offset without mutating committed core state object references unexpectedly.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_scene.py -v`  
Expected: FAIL.

- [ ] **Step 3: Implement minimal scene model**

Keep focused: data for drawlist adapter and hit-testing.

- [ ] **Step 4: Run test to verify it passes**

Run same command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/scene.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py
git commit -m "feat(workspace-shell-dpg): add UI-free scene model"
```

### Task 4: Hit-testing and selection

**Files:**
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/hittest.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_hittest.py`

**Interfaces:**
- Consumes: `camera`, `scene` records.
- Produces: `hit_test(scene, camera, screen_x, screen_y) -> placement/card id or None`; selection helpers (single-select minimal). Deterministic z-order rule (document it).

- [ ] **Step 1: Write failing hit-test tests**

```python
# hit inside a card's world bounds returns id; outside returns None; topmost wins when overlapping
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_hittest.py -v`  
Expected: FAIL.

- [ ] **Step 3: Implement minimal hit-testing**

Use camera `screen_to_world` and bounds checks; no DPG.

- [ ] **Step 4: Run test to verify it passes**

Run same command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/hittest.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_hittest.py
git commit -m "feat(workspace-shell-dpg): add hit-testing and selection helpers"
```

### Task 5: Gesture mapping to view-local commands

**Files:**
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/gestures.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_gestures.py`

**Interfaces:**
- Consumes: `workspace_core.commands` (`Command`, `CommandScope`), camera/scene/hittest helpers.
- Produces: pure helpers that turn drag start/move/end into transient preview updates and a committed `move_placement` view-local command with world deltas (or screen-to-world converted). No DPG.

- [ ] **Step 1: Write failing gesture tests**

Test: drag end produces `Command(name="move_placement", scope=VIEW_LOCAL, reversible=True, payload=...)` with expected delta/placement; click without drag does not produce move command.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_gestures.py -v`  
Expected: FAIL.

- [ ] **Step 3: Implement minimal gesture interpreter**

Keep policy out (dispatcher enforces); map intent to command.

- [ ] **Step 4: Run test to verify it passes**

Run same command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/gestures.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_gestures.py
git commit -m "feat(workspace-shell-dpg): map gestures to view-local commands"
```

### Task 6: DPG drawlist adapter (render + input wiring)

**Files:**
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py`
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/__main__.py` (manual smoke)
- Test: unit tests remain green; no mandatory headless DPG render test.

**Interfaces:**
- Consumes: `camera`, `scene`, `hittest`, `gestures`, `workspace_core.Dispatcher`/`WorkspaceState`/`History`.
- Produces: functions/classes to build a DPG window + `drawlist`, render cards/labels/selection from scene using `world_to_screen`, handle mouse/wheel for pan/zoom/select/drag, dispatch committed commands, and show a minimal right-click placeholder menu (e.g. "Represent as..." placeholder / inspect). No `node_editor`.

- [ ] **Step 1: Write/confirm manual smoke checklist (no headless DPG test required)**

Document in `__main__` docstring or `workspace_shell_dpg/README.md` (optional): launch, see cards, pan/zoom, select, drag moves card, position persists in session state via command.

- [ ] **Step 2: Implement minimal adapter**

Keep DPG-specific code isolated. Use `add_drawlist`/`draw_rectangle`/`draw_text`/handlers; compute positions via camera. Use `get_drawing_mouse_pos` or local mouse coords consistently with transform.

- [ ] **Step 3: Run pure unit tests to verify no regression**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_*.py tests/unit/test_workspace_core_*.py -v`  
Expected: PASS.

- [ ] **Step 4: Manual smoke (when display available)**

Run: `cd hypergraph-easy-library && ../.venv/bin/python -m workspace_shell_dpg` (or documented entry point) from worktree with DPG deps available. Verify: no node editor, pan/zoom/drag/select work. Record result in report/commit message notes if needed.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg
git commit -m "feat(workspace-shell-dpg): add drawlist canvas adapter and smoke entry"
```

### Task 7: Verification, exports, and handoff notes

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/__init__.py` (minimal exports)
- Modify/Create: small README or docstring notes if useful
- Test: full unit baseline

**Interfaces:**
- Produces: stable minimal imports for manual launch/integration; notes for Plan 3 (representations) and portal hooks.

- [ ] **Step 1: Add/adjust exports smoke test only if valuable**

Keep minimal.

- [ ] **Step 2: Run unit baseline**

Run: `./tasks.sh test-unit` (or equivalent).  
Expected: workspace_core/shell unit tests PASS; known pre-existing failures unchanged and reported.

- [ ] **Step 3: Verify no node_editor usage**

Run: `rg -n "node_editor|get_selected_nodes|add_node\\(|mvNode" hypergraph-easy-library/src/workspace_shell_dpg editor` (expect matches only in legacy `editor/` if any, none in `workspace_shell_dpg`).

- [ ] **Step 4: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_*.py
git commit -m "chore(workspace-shell-dpg): finalize plan 2 verification and exports"
```

## Self-Review Notes (planner)

- Spec coverage: Plan 2 delivers Slice A/minimal Step 5 renderer goals (custom infinite canvas via drawlist, camera/transform, hit-test/selection, gesture→command, no node_editor) on top of Plan 1 command seam. It defers rich representations, full portal rendering/projection UI, file operations, and named relations to later plans.
- DPG testing constraint is explicit; pure logic is TDD-covered.
- Names/interfaces: `workspace_shell_dpg.camera.Camera`, `scene`, `hittest.hit_test`, `gestures` producing `workspace_core.commands.Command`, `adapter_dpg` consuming `workspace_core.Dispatcher/WorkspaceState/History` — keep stable or update plan/tests together.
- Risk: coordinate conventions (screen y, drawlist origin, zoom anchor) must be consistent; tests must pin the chosen convention.
