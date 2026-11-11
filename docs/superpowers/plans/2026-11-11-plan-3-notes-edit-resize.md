# Plan 3 Step 1A — Virtual Notes: Add, Edit, View Full, Resize/Reflow Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add durable virtual notes that can be created from empty canvas, edited in a DPG multiline popup, viewed as wrapped/clipped text on the card, and resized via a bottom-right handle with Pillow-based reflow.

**Architecture:** Extend the drawlist shell (`workspace_shell_dpg`) with pure helpers for Pillow text layout, resize/handle hit-testing and gestures, and scene preview state; route all committed changes (`add_note`, `set_note_text`, `resize_placement`, plus existing move/set-representation) through `workspace_core.Dispatcher` into the shell `SceneState`. Keep pure modules DPG-free; adapter owns DPG widgets, menus, popups, and drawlist rendering.

**Tech Stack:** Python 3.13, pytest, DearPyGUI 2.3.1 (adapter only), Pillow (text measurement/wrapping), existing `workspace_core` (Command/Dispatcher/History) and `workspace_shell_dpg` (Scene/Camera/gestures/hittest/menu/persistence).

**Spec:** `docs/superpowers/specs/2026-11-11-plan-3-notes-edit-resize-design.md` (approved 2026-11-11)

## Global Constraints

- Work on `secondary-main`; do not merge into `main` until redesign work is ready.
- Filesystem remains read-only in this slice (no file create/rename/move/copy/delete/content edits). Notes are canvas-local durable virtual notes.
- All committed scene/view-state mutations go through `workspace_core.Dispatcher`/commands; only transient interaction previews live outside commands.
- Pure modules (`workspace_core`, and `workspace_shell_dpg` helpers except the DPG adapter edge) must not import `dearpygui`. No `node_editor` APIs in `workspace_shell_dpg`.
- Durable virtual notes persist in `.canvas/shell_canvas.json` (atomic save); ephemeral objects are never persisted. Existing saved virtual notes and file-backed view state must keep loading/saving correctly.
- New commands: `VIEW_LOCAL`, `reversible=True`, recorded in `History` (consistent with existing behavior). Actual `undo()` execution is out of scope.
- New note `placement_id`: unique, stable, UUID-based (e.g. `note:<uuid4-hex>`), never colliding with `fs:` ids; persisted.
- Resize enabled for all cards in this slice via bottom-right handle, minimum **120×80 px**, with an easy extension point to restrict by representation/type later.
- Wrap/measure with **Pillow** against an explicit font/size; measurement and draw must use consistent metrics assumptions (builder may choose a concrete default font path/fallback documented in code).
- Plain-English comment above every function and above non-obvious logical steps; keep comments accurate. Conventional commits; run `./tasks.sh test` before finishing.

## Review Focus

1. **Font availability/fallback (Pillow):** if the chosen TrueType font is missing, wrapping/loading must not crash the shell — expect a deterministic fallback (e.g. `ImageFont.load_default()` or a bundled/system fallback) and tests that do not depend on a machine-specific font path.
2. **Resize vs move hit priority:** pointer in the bottom-right handle must start resize (not move) even when inside the card body; outside handle but inside card must move; tests must pin corner-wins behavior at min size (120×80).
3. **Transient preview isolation:** resize/drag previews must not mutate committed `x/y/w/h` and must clear on end/cancel; `effective_position`/effective size used for render/hittest must reflect active preview.
4. **Persistence compatibility:** saving/loading must preserve `note_text`, resized `w/h`, position, `representation_id`, `ephemeral=False`, and not resurrect ephemeral helpers or break existing v1/v2 sidecars and file-backed records.
5. **Command/policy boundary:** `add_note`, `set_note_text`, `resize_placement` must be view-local, reversible, dispatched through `Dispatcher`, applied in shell `SceneState._apply_command` (and rejected cleanly for unknown/malformed targets), and recorded in history on success (no history on rejected/unhandled).

---

## File Structure

- Create: `hypergraph-easy-library/src/workspace_shell_dpg/text_layout.py` — pure Pillow-based note font loading and text wrapping/clipping to pixel bounds (no DPG).
- Modify: `hypergraph-easy-library/pyproject.toml` — add `Pillow` runtime dependency.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/scene.py` — resize preview state, `effective_size`, helpers to create/apply note and size/text updates as needed by pure logic.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/gestures.py` — `ResizeGesture` producing `resize_placement` command.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/hittest.py` — bottom-right resize-handle detection with priority helpers.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/menu.py` — canvas/empty-canvas menu model helpers and/or card edit-note action support as needed.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py` — representation-aware render (wrapped/clipped note text), resize/move dispatch, empty-canvas add-note flow, note edit popup, `SceneState` handling of `add_note`/`set_note_text`/`resize_placement`.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/__init__.py` — export new public helpers only if consistent with existing package surface (keep minimal).
- Create/Modify tests:
  - Create: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_text_layout.py`
  - Modify: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py`
  - Modify: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_gestures.py`
  - Modify: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_hittest.py`
  - Modify: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py`
  - Modify: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py`
  - (Optionally create) `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_menu.py` if menu helpers are factored out.

## Interfaces & conventions (use these consistently)

- `SceneCard`: existing fields include `placement_id,x,y,w,h,label,kind,selected,representation_id,ephemeral,note_text,source_path`.
- `SceneState._apply_command(self, command) -> bool` in `adapter_dpg.py` applies committed commands to the live `Scene` and returns `True` only when handled/applied; dispatcher records history only on `result.ok`.
- Commands via `Command(name=..., scope=CommandScope.VIEW_LOCAL, reversible=True, payload={...})`.
- `DragGesture(scene, camera, placement_id, start_sx, start_sy).move(sx,sy) / .end(sx,sy) -> Command|None` clears preview on end.
- `hit_test(scene, camera, screen_x, screen_y) -> placement_id | None` returns topmost card (later in `scene.cards` on top).
- `MenuModel/Section/Item` in `menu.py`; `build_context_menu(target, registry)` returns card menu.

---

### Task 1: Add Pillow and implement pure text wrapping/layout

**Files:**
- Modify: `hypergraph-easy-library/pyproject.toml`
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/text_layout.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_text_layout.py`

**Interfaces:**
- Produces: `load_note_font(size: int = 14) -> ImageFont.ImageFont|ImageFont.FreeTypeFont` (deterministic fallback, never raises for missing font file), `wrap_note_text(text: str, max_width_px: int, font, max_lines: int | None = None) -> list[str]` (word-wrap by Pillow measurement, preserves explicit newlines, clips to `max_lines` when provided), `layout_note_text(text: str, max_width_px: int, max_height_px: int, font, line_spacing: int = 4) -> list[str]` (returns wrapped lines that fit within height).

- [ ] **Step 1: Write the failing layout tests**

```python
from PIL import ImageFont

from workspace_shell_dpg.text_layout import layout_note_text, load_note_font, wrap_note_text


def test_load_note_font_returns_usable_font_without_raising():
    font = load_note_font(14)
    assert font is not None
    assert hasattr(font, "getlength") or hasattr(font, "getsize")


def test_wrap_note_text_respects_explicit_newlines_and_width():
    font = load_note_font(14)
    lines = wrap_note_text("hello world\nagain", max_width_px=200, font=font)
    assert lines[0].startswith("hello")
    assert "again" in lines


def test_layout_note_text_clips_lines_to_available_height():
    font = load_note_font(14)
    text = "line\n" * 50
    lines = layout_note_text(text, max_width_px=300, max_height_px=24, font=font, line_spacing=2)
    assert isinstance(lines, list)
    assert len(lines) >= 0
    assert len(lines) < 50
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_text_layout.py -v`
Expected: FAIL (module/function missing).

- [ ] **Step 3: Add dependency and implement `text_layout.py`**

Add `"Pillow>=10"` (or a compatible version) to `[project.dependencies]` in `hypergraph-easy-library/pyproject.toml`. Implement `load_note_font` to try a reasonable TrueType font (e.g. DejaVuSans from common paths) and fall back to `ImageFont.load_default()`; implement `wrap_note_text` by splitting paragraphs on `\n`, then greedily wrapping words using `font.getlength` (fallback to `getbbox`/`getsize` for default font compatibility); implement `layout_note_text` to compute line height from font metrics and return only lines that fit `max_height_px`. Keep all functions DPG-free and pure.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_text_layout.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/pyproject.toml hypergraph-easy-library/src/workspace_shell_dpg/text_layout.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_text_layout.py
git commit -m "feat(shell): add Pillow text layout helpers for note wrapping"
```

---

### Task 2: Scene resize preview and effective size

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/scene.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py`

**Interfaces:**
- Produces: `Scene.set_resize_preview(placement_id: str, dw: float, dh: float) -> None`, `Scene.clear_resize_preview(placement_id: str | None = None) -> None`, `Scene.effective_size(placement_id: str) -> tuple[float, float]` returning committed `w,h` plus active resize preview delta. `effective_position` remains unchanged.

- [ ] **Step 1: Write the failing resize-preview tests**

```python
def test_scene_resize_preview_does_not_mutate_committed_size():
    card = SceneCard(placement_id="n1", x=10, y=20, w=160, h=80, kind="note")
    scene = Scene(cards=[card])

    scene.set_resize_preview("n1", dw=40, dh=30)

    assert (card.w, card.h) == (160, 80)
    assert scene.effective_size("n1") == (200, 110)

    scene.clear_resize_preview("n1")
    assert scene.effective_size("n1") == (160, 80)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_scene.py -v`
Expected: FAIL (missing resize preview methods).

- [ ] **Step 3: Implement resize preview in `Scene`**

Add `_resize_preview: dict[str, tuple[float, float]]` (init=False) paralleling `_drag_preview`; implement `set_resize_preview`, `clear_resize_preview`, and `effective_size`; keep committed card fields authoritative.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_scene.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/scene.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py
git commit -m "feat(shell): add scene resize preview state"
```

---

### Task 3: Resize handle hit-testing

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/hittest.py`
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/scene.py` (only if needed for effective bounds helpers)
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_hittest.py`

**Interfaces:**
- Produces: `RESIZE_HANDLE_PX: int = 16` (or similar constant) and `hit_test_resize_handle(scene: Scene, camera: Camera, screen_x: float, screen_y: float, handle_px: int = RESIZE_HANDLE_PX) -> str | None` returning topmost card id whose bottom-right handle contains the point; handle is evaluated in screen space relative to the card’s screen rect (using effective position/size) so corner wins consistently. Existing `hit_test` behavior unchanged for body hits except callers should check handle first.

- [ ] **Step 1: Write the failing handle hit tests**

```python
from workspace_shell_dpg.hittest import RESIZE_HANDLE_PX, hit_test_resize_handle


def test_hit_test_resize_handle_returns_card_in_bottom_right_corner():
    scene = Scene(cards=[SceneCard(placement_id="n1", x=10, y=10, w=160, h=80)])
    camera = Camera()
    # inside bottom-right corner (screen == world at zoom 1, pan 0)
    assert hit_test_resize_handle(scene, camera, screen_x=168, screen_y=88) == "n1"


def test_hit_test_resize_handle_returns_none_inside_body_away_from_corner():
    scene = Scene(cards=[SceneCard(placement_id="n1", x=10, y=10, w=160, h=80)])
    camera = Camera()
    assert hit_test_resize_handle(scene, camera, screen_x=40, screen_y=40) is None


def test_hit_test_resize_handle_respects_topmost_card():
    scene = Scene(cards=[
        SceneCard(placement_id="bottom", x=0, y=0, w=200, h=200),
        SceneCard(placement_id="top", x=50, y=50, w=200, h=200),
    ])
    camera = Camera()
    assert hit_test_resize_handle(scene, camera, screen_x=248, screen_y=248) == "top"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_hittest.py -v`
Expected: FAIL (missing handle API).

- [ ] **Step 3: Implement handle hit-testing**

Compute card screen rect from `camera.world_to_screen` of effective position/size; a point hits the handle when within `handle_px` of the bottom-right edges inside the card. Iterate `reversed(scene.cards)` for topmost-first. Keep DPG-free.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_hittest.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/hittest.py hypergraph-easy-library/src/workspace_shell_dpg/scene.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_hittest.py
git commit -m "feat(shell): add resize handle hit-testing"
```

---

### Task 4: Resize gesture producing `resize_placement` command

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/gestures.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_gestures.py`

**Interfaces:**
- Produces: `ResizeGesture(scene, camera, placement_id, start_sx, start_sy, min_w=120.0, min_h=80.0)` with `.move(sx, sy)` setting resize preview (dw,dh from screen delta / zoom, clamped so `w+dw >= min_w`, `h+dh >= min_h`) and `.end(sx, sy) -> Command|None` clearing preview and returning `Command(name="resize_placement", scope=VIEW_LOCAL, reversible=True, payload={"placement_id": ..., "w": <new_w>, "h": <new_h>})` when size changed, else `None`.

- [ ] **Step 1: Write the failing resize gesture tests**

```python
from workspace_shell_dpg.gestures import ResizeGesture


def test_resize_gesture_end_produces_resize_command_and_clears_preview():
    scene = Scene(cards=[SceneCard(placement_id="n1", x=10, y=20, w=160, h=80)])
    camera = Camera(zoom=2.0)
    gesture = ResizeGesture(scene, camera, placement_id="n1", start_sx=0, start_sy=0)

    gesture.move(40, 20)
    assert scene.effective_size("n1") == (180.0, 90.0)

    cmd = gesture.end(40, 20)
    assert cmd is not None
    assert cmd.name == "resize_placement"
    assert cmd.scope == CommandScope.VIEW_LOCAL
    assert cmd.reversible is True
    assert cmd.payload == {"placement_id": "n1", "w": 180.0, "h": 90.0}
    assert scene.effective_size("n1") == (160.0, 80.0)


def test_resize_gesture_enforces_minimum_size():
    scene = Scene(cards=[SceneCard(placement_id="n1", x=0, y=0, w=160, h=100)])
    camera = Camera()
    gesture = ResizeGesture(scene, camera, placement_id="n1", start_sx=0, start_sy=0, min_w=120.0, min_h=80.0)

    gesture.move(-200, -200)
    assert scene.effective_size("n1") == (120.0, 80.0)


def test_resize_gesture_without_change_returns_none():
    scene = Scene(cards=[SceneCard(placement_id="n1", x=0, y=0, w=160, h=80)])
    camera = Camera()
    gesture = ResizeGesture(scene, camera, placement_id="n1", start_sx=5, start_sy=5)

    assert gesture.end(5, 5) is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_gestures.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement `ResizeGesture`**

Track start committed `w,h` (or derive from card minus preview), compute dw/dh in world units, clamp to min, update preview via `scene.set_resize_preview` (store dw,dh), and on `end` clear preview and emit command with resulting absolute `w,h` when changed.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_gestures.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/gestures.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_gestures.py
git commit -m "feat(shell): add resize gesture command"
```

---

### Task 5: Command application for add/set-text/resize in shell state

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py` (`SceneState._apply_command`)
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/scene.py` (optional small helpers if useful)
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py` (extend) and/or create `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_commands.py`

**Interfaces:**
- Produces: `SceneState._apply_command` handles
  - `add_note`: payload includes at least `placement_id`, `x`, `y`, `w`, `h`, `label`, `kind="note"`, `representation_id="virtual_note"`, `note_text`, `ephemeral=False`, `source_path=None` (exact keys flexible but must create a durable note card appended to scene).
  - `set_note_text`: payload `{"placement_id": str, "note_text": str}` updates existing card; returns `False` if missing card/payload.
  - `resize_placement`: payload `{"placement_id": str, "w": number, "h": number}` sets card size (enforce min 120x80 defensively) for existing card; returns `False` if missing.
- All dispatched via `Dispatcher(SceneState(scene), history=History())` as in existing tests.

- [ ] **Step 1: Write failing command tests**

```python
def test_add_note_command_creates_durable_virtual_note_via_dispatcher():
    scene = Scene(cards=[])
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)
    cmd = Command(name="add_note", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={
        "placement_id": "note:abc123", "x": 50, "y": 60, "w": 180, "h": 120,
        "label": "New note", "kind": "note", "representation_id": "virtual_note",
        "note_text": "New note", "ephemeral": False, "source_path": None,
    })
    result = dispatcher.dispatch(cmd)
    assert result.ok is True
    card = scene.card_by_id("note:abc123")
    assert card.kind == "note" and card.note_text == "New note" and card.ephemeral is False
    assert [e.name for e in history.entries] == ["add_note"]


def test_set_note_text_command_updates_note_text():
    scene = Scene(cards=[SceneCard("n1", 0, 0, 160, 80, kind="note", note_text="old")])
    dispatcher = Dispatcher(SceneState(scene), history=History())
    result = dispatcher.dispatch(Command(name="set_note_text", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={"placement_id": "n1", "note_text": "new"}))
    assert result.ok is True
    assert scene.card_by_id("n1").note_text == "new"


def test_resize_placement_command_updates_size_and_enforces_minimum():
    scene = Scene(cards=[SceneCard("n1", 0, 0, 160, 80, kind="note")])
    dispatcher = Dispatcher(SceneState(scene), history=History())
    ok = dispatcher.dispatch(Command(name="resize_placement", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={"placement_id": "n1", "w": 200, "h": 150}))
    assert ok.ok is True and scene.card_by_id("n1").w == 200 and scene.card_by_id("n1").h == 150
    dispatcher.dispatch(Command(name="resize_placement", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={"placement_id": "n1", "w": 10, "h": 10}))
    assert scene.card_by_id("n1").w >= 120 and scene.card_by_id("n1").h >= 80


def test_note_commands_reject_unknown_or_incomplete_targets():
    scene = Scene(cards=[SceneCard("n1", 0, 0, 160, 80, kind="note", note_text="old")])
    dispatcher = Dispatcher(SceneState(scene), history=History())
    assert dispatcher.dispatch(Command(name="set_note_text", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={"placement_id": "missing", "note_text": "x"})).ok is False
    assert dispatcher.dispatch(Command(name="resize_placement", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={"placement_id": "missing", "w": 1, "h": 1})).ok is False
    assert scene.card_by_id("n1").note_text == "old"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_representations.py tests/unit/test_workspace_shell_dpg_commands.py -v` (adjust to file used)
Expected: FAIL.

- [ ] **Step 3: Implement command handling**

In `SceneState._apply_command`, add branches for `add_note` (construct/append `SceneCard` with provided fields; reject if missing placement_id or duplicate), `set_note_text` (update existing card), `resize_placement` (clamp to min 120x80 then set). Keep behavior consistent with existing `False` on unhandled/invalid.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_representations.py tests/unit/test_workspace_shell_dpg_commands.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py hypergraph-easy-library/src/workspace_shell_dpg/scene.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_commands.py
git commit -m "feat(shell): apply add-note, text, and resize commands in scene state"
```

---

### Task 6: Menu support for adding and editing notes

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/menu.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py` or `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_menu.py`

**Interfaces:**
- Produces: a pure way to build an empty-canvas menu including **“Add note”** (e.g. `build_canvas_menu(world_x: float, world_y: float) -> MenuModel` or `canvas_menu_items(...)`) whose action builds an `add_note` command with a generated/default payload template or with a provided factory; and card menu for note cards includes **“Edit note”** action that builds an `edit_note`/intent command or is identifiable so adapter can open popup (spec allows “Edit note” reachable; if action is represented as a command, use a clear view-local name like `edit_note` with `placement_id` payload that adapter handles by opening popup without mutating text — implement consistently and test). Keep DPG-free.

- [ ] **Step 1: Write failing menu tests**

```python
from workspace_shell_dpg.menu import build_canvas_menu  # or chosen API


def test_canvas_menu_includes_add_note_action():
    model = build_canvas_menu(world_x=100.0, world_y=200.0)
    labels = [item.label for item in model.items]
    assert "Add note" in labels


def test_card_menu_includes_edit_note_for_virtual_note():
    card = SceneCard("n1", 0, 0, 160, 80, label="Note", kind="note", representation_id="virtual_note")
    model = build_context_menu(target=card, registry=default_registry())
    labels = [item.label for item in model.items]
    assert "Edit note" in labels
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_representations.py tests/unit/test_workspace_shell_dpg_menu.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement menu additions**

Add `build_canvas_menu` (and any helper to construct an `add_note` `ActionDescriptor`/command with placeholder `New note`, default size >= 120x80, position args, generated note id left to adapter/caller if easier — be explicit and consistent) and include “Edit note” for cards where `kind == "note"` (or virtual-note representation) in `build_context_menu`. If “Edit note” is modeled as a command, define it as view-local/non-state-mutating intent handled specially by adapter (document in code) so dispatcher/persistence boundaries remain clear.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_representations.py tests/unit/test_workspace_shell_dpg_menu.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/menu.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_menu.py
git commit -m "feat(shell): add canvas and note edit menu actions"
```

---

### Task 7: Adapter integration (render, resize/move, add/edit flows)

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py`
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/__init__.py` (if exporting new helpers)
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py` and any adapter-adjacent pure tests added earlier (DPG runtime not required for these)

**Interfaces:**
- Produces: representation-aware `render(scene,camera,drawlist)` that for virtual notes (`representation_id=="virtual_note"` or view kind note) draws wrapped/clipped `note_text` (placeholder when empty) using `text_layout` (Pillow) and card inner bounds, and for other cards preserves current label/path-name display; effective size used for card rect and clipping. Input: mousedown checks resize handle first (`hit_test_resize_handle`) to start `ResizeGesture`, else body `hit_test` to start `DragGesture` or pan; mouse move/release update commit resize or move via dispatcher then `persist_now()` and redraw. Right-click on empty canvas shows canvas menu with “Add note” creating durable note at click world pos (unique `note:<uuid4>` id, default size >=120x80, placeholder `New note`), dispatches `add_note`, selects it, opens edit popup. Right-click on card shows card menu; “Edit note” opens multiline popup; popup save dispatches `set_note_text`, persists, redraws. Canvas context menu should not rely solely on left-drag state.

- [ ] **Step 1: Write/adjust failing pure-adjacent tests if any gap remains**

Add or extend tests (no DPG) that prove: add-note command payload shape produced by helper/factory matches `SceneState` expectations; persistence round-trip after `add_note`/`set_note_text`/`resize_placement` via dispatcher preserves fields. Example:

```python
def test_note_add_edit_resize_persist_round_trip(tmp_path):
    scene = Scene(cards=[])
    dispatcher = Dispatcher(SceneState(scene), history=History())
    dispatcher.dispatch(Command(name="add_note", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={
        "placement_id": "note:u1", "x": 10, "y": 20, "w": 180, "h": 120,
        "label": "New note", "kind": "note", "representation_id": "virtual_note",
        "note_text": "hello", "ephemeral": False, "source_path": None,
    }))
    dispatcher.dispatch(Command(name="set_note_text", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={"placement_id": "note:u1", "note_text": "updated"}))
    dispatcher.dispatch(Command(name="resize_placement", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={"placement_id": "note:u1", "w": 220, "h": 140}))
    save_shell_canvas(tmp_path, scene)
    loaded = load_shell_canvas(tmp_path)
    card = loaded.card_by_id("note:u1")
    assert card.note_text == "updated" and card.w == 220 and card.h == 140 and card.ephemeral is False
```

- [ ] **Step 2: Run test to verify it fails/passes as expected before wiring**

Run: targeted persistence/command tests for the new case.
Expected: FAIL before full implementation, or PASS if Tasks 1–6 already satisfy them (then proceed to wire adapter).

- [ ] **Step 3: Implement adapter integration**

Update `render` to compute effective rect (`effective_position`, `effective_size`) and draw note body text via `layout_note_text`/`wrap_note_text` + `load_note_font` (cache font in module/closure to avoid reload per card if cheap) clipped to inner area; keep file-backed labels readable. In handlers: track `resize` gesture separately from `drag`; on left down prefer resize handle; on right down on empty canvas open canvas menu and on card open card menu; implement `show_edit_popup(card)` with multiline input and Save/Cancel; implement add-note flow generating unique id (`uuid.uuid4().hex` prefixed) and committing via dispatcher before opening popup; persist after committed add/set-text/resize/move. Ensure `SceneState` import/availability remains consistent.

- [ ] **Step 4: Run targeted tests**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_scene.py tests/unit/test_workspace_shell_dpg_gestures.py tests/unit/test_workspace_shell_dpg_hittest.py tests/unit/test_workspace_shell_dpg_persistence.py tests/unit/test_workspace_shell_dpg_representations.py tests/unit/test_workspace_shell_dpg_menu.py tests/unit/test_workspace_shell_dpg_text_layout.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py hypergraph-easy-library/src/workspace_shell_dpg/__init__.py hypergraph-easy-library/tests
git commit -m "feat(shell): add note add/edit popup, wrapped rendering, and resize interaction"
```

---

### Task 8: Verification, cleanup, and docs/state alignment

**Files:**
- Modify (if needed): `docs/tutorials/extending-representations.md` (only if API/examples changed; keep accurate)
- Modify (if needed): `hypergraph-easy-library/src/workspace_shell_dpg/README.md` (smoke checklist reflects add/edit/resize)
- Modify (if required by repo workflow): `PROJECT_STATE.md`, `NEXT_STEPS.md`, `work_logs/2026-11-11_*` (create log entry for this slice)

**Interfaces:**
- Produces: green full suite, updated docs reflecting new menu/actions/resize behavior where relevant, and accurate project state.

- [ ] **Step 1: Run unit and full test baselines**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && ./tasks.sh test-unit` then `./tasks.sh test`
Expected: PASS (all existing + new tests green).

- [ ] **Step 2: Run coupling/sanity checks**

Run:
`cd /home/kris/00___Castle/07__WorkShops/hypergraph && rg -n "import dearpygui|from dearpygui" hypergraph-easy-library/src/workspace_core hypergraph-easy-library/src/workspace_shell_dpg/text_layout.py hypergraph-easy-library/src/workspace_shell_dpg/scene.py hypergraph-easy-library/src/workspace_shell_dpg/gestures.py hypergraph-easy-library/src/workspace_shell_dpg/hittest.py hypergraph-easy-library/src/workspace_shell_dpg/menu.py hypergraph-easy-library/src/workspace_shell_dpg/persistence.py hypergraph-easy-library/src/workspace_shell_dpg/folder_scene.py hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py`
`cd /home/kris/00___Castle/07__WorkShops/hypergraph && rg -n "node_editor" hypergraph-easy-library/src/workspace_shell_dpg`
Expected: no DPG imports in those pure modules; no `node_editor` matches.

- [ ] **Step 3: Update docs/state if behavior or APIs changed**

Adjust README/tutorial text only where now inaccurate (mention add note/edit popup/resize). If repo workflow requires, add a short work log and update `PROJECT_STATE.md`/`NEXT_STEPS.md` to reflect Step 1A completion and next steps.

- [ ] **Step 4: Commit**

```bash
git add -A
git commit -m "docs: record Step 1A notes edit/resize slice" # or split if needed
```

---

## Spec coverage (self-review map)

- Add via right-click empty canvas + placeholder + open popup: Tasks 5,6,7
- Popup edit/save `note_text` via command/persist: Tasks 5,6,7,8
- Wrapped/clipped view with Pillow reflow on resize: Tasks 1,7
- Bottom-right resize handle, min 120×80, committed reversible command, preview: Tasks 2,3,4,5,7
- Durable persistence/ephemeral exclusion/compat: Task 8 verification (and existing + new persistence tests)
- Dispatcher boundary, no DPG in pure modules, no `node_editor`: all tasks + Task 8 checks
- File-backed cards remain read-only/default behavior preserved: Task 7 render + Task 8 full suite

## Notes for executor

- Follow TDD per task: write failing test, see it fail for the expected reason, implement minimal code, pass, commit.
- DPG GUI behavior is hard to automate headless; keep logic in pure/testable helpers and verify full suite. A manual smoke (`cd hypergraph-easy-library && ../.venv/bin/python -m workspace_shell_dpg [folder]`) is useful if a display is available but not required for automated completion.
- If `Pillow` is not yet installed in `.venv`, run the project setup (`./tasks.sh test` will set up venv; or install editable dev deps) before running tests.