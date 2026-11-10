# Plan 3 — Representation System Foundation (Thin Slice) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a toolkit-neutral representation contract/registry and command-mapped menu/actions to the drawlist shell, proving Fallback and Virtual note representations with virtual notes durably persisted in `.canvas` (distinct from non-persisted ephemeral helpers), plus a tutorial for extending representations.

**Architecture:** Build on Plan 1 `workspace_core` and Plan 2 `workspace_shell_dpg` (strangler, no `node_editor`). Put pure, toolkit-neutral representation contracts, registry, action/command factories, and menu-model data in `workspace_core.representations` (or equivalent pure module) so the DPG adapter consumes data, not meaning. Extend shell scene/state to carry representation identity and note data; apply committed representation changes via `Dispatcher` view-local commands (`set_representation`). Persist durable virtual notes and their view/representation state to a namespaced `.canvas` sidecar for the new shell with atomic writes; never persist ephemeral objects. Keep DPG code thin and manual-smoke only.

**Tech Stack:** Python 3.13, `workspace_core`, `workspace_shell_dpg`, DearPyGUI 2.3.1 (adapter only), pytest, dataclasses/typing/json/pathlib/tempfile/os.

**Spec:** `docs/superpowers/specs/2026-11-10-plan-3-representation-foundation-design.md` (approved 2026-11-10, user-approved with virtual-note `.canvas` persistence, ephemeral distinction, tutorial), `docs/superpowers/specs/redesign/step-03-representation-system.md`, with context from `docs/superpowers/specs/redesign/step-04-canvas-overlay-model.md` and `docs/superpowers/specs/redesign/step-06-persistence-migration.md`.

## Global Constraints

- **Branch/main:** work on `secondary-main`; do not merge into `main` until all redesign work is done.
- **Base:** build on existing `workspace_core` and `workspace_shell_dpg` (`cddf492`/`bca1133` lineage). Do not reimplement Plan 1/2 foundations.
- **No `node_editor` / no legacy coupling:** new shell must not use DPG node-editor APIs and must not depend on legacy `editor/` or `hypergraph_easy` UI behavior.
- **One mutation path:** committed representation/placement/view-state changes go through `workspace_core.Dispatcher` commands and policy checks; DPG handlers translate input to commands and must not directly mutate committed core/shell state except transient preview state.
- **Virtual notes durable, not ephemeral:** virtual note content/placement/representation state is persisted in `.canvas` (atomic). Ephemeral helper objects are distinct and must not be written to `.canvas`.
- **Toolkit-neutral contracts where practical:** representation/action/menu meaning is pure data/logic; DearPyGUI only renders menus/inspect/drawlist.
- **TDD for pure logic:** contracts, registry resolution/precedence, action→command factories, command application, persistence round-trips, and menu-model building have unit tests. DPG adapter behavior is manual-smoke (display required).
- **Persistence safety:** atomic writes (temp + replace), no writes outside the canvas sidecar for this feature, versioned/namespaced format compatible in spirit with existing `.canvas` practices; full legacy migration out of scope.
- **Run tests:** targeted during tasks; run `./tasks.sh test-unit` and report `./tasks.sh test` impact before finishing. Keep existing fragility boundaries (no DPG import in pure modules).

## Review Focus

- **Command boundary for representation changes:** “Represent as…” and any committed note/view action dispatch `Command` via `Dispatcher` (view-local, reversible where specified); failed apply/policy leaves state consistent (no silent direct mutation).
- **Virtual note persistence vs ephemeral:** saving a canvas writes durable virtual notes/placements/representation choices to `.canvas` and round-trips them; objects marked ephemeral are never serialized; loading does not resurrect ephemeral state.
- **Registry determinism/precedence:** applicable representations and default/explicit resolution are deterministic (explicit choice > context/default mapping > fallback) and covered by tests.
- **No `node_editor` / no legacy mutation path:** `workspace_shell_dpg` contains no node-editor APIs and no direct committed-state mutation in handlers; pure modules do not import `dearpygui`.
- **`.canvas` write safety:** persistence uses atomic replace, creates sidecar safely, and does not corrupt/overwrite unrelated legacy `canvas.json` semantics unexpectedly (use a distinct namespaced file for the new shell unless plan states otherwise).

---

## File Structure

- Create/Modify (pure contracts): `hypergraph-easy-library/src/workspace_core/representations.py` — representation spec/contract, applicability context, action descriptors, registry, menu-model data, command factories (e.g. `set_representation`).
- Modify: `hypergraph-easy-library/src/workspace_core/__init__.py` — export minimal public representation APIs if useful.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/scene.py` — extend `SceneCard`/`Scene` with `representation_id`, note/content fields, and `ephemeral` distinction needed for durable virtual notes.
- Create (shell pure helpers): `hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py` (or similar) — concrete Fallback and Virtual note specs and default registration for the demo shell.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/gestures.py` and/or `adapter_dpg.py` integration — keep drag/move command flow; add command application support for representation changes in shell state.
- Create (persistence): `hypergraph-easy-library/src/workspace_shell_dpg/persistence.py` — save/load shell canvas state (virtual notes, placements, representation choices, non-ephemeral only) to `.canvas/shell_canvas.json` (versioned) with atomic writes.
- Create (pure menu): `hypergraph-easy-library/src/workspace_shell_dpg/menu.py` — build toolkit-neutral menu model (“Represent as…”, Inspect, actions) from registry/target/policy context.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py` — render menu model, dispatch representation commands, show Inspect, load/save persisted virtual notes on open/change (as designed).
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/__main__.py` (and/or demo setup) — demonstrate Fallback + persisted Virtual note and switching.
- Create: `hypergraph-easy-library/tests/unit/test_workspace_core_representations.py` — contracts, registry, action→command, menu model data.
- Create: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py` — scene/state command application for `set_representation` and shell integration helpers.
- Create: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py` — `.canvas` save/load round-trip, atomic behavior expectations, ephemeral exclusion.
- Create: `docs/tutorials/extending-representations.md` — tutorial for extending the editor/shell with a new representation.

### Task 1: Representation contracts and registry (pure core)

**Files:**
- Create: `hypergraph-easy-library/src/workspace_core/representations.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_core_representations.py`

**Interfaces:**
- Consumes: `workspace_core.commands.Command`, `CommandScope`.
- Produces: `RepresentationSpec` (or equivalent) with `id`, `label`, applicability check, priority/default hints, render/view hints; `ActionDescriptor` that can produce a `Command`; `RepresentationRegistry` with `register`, `get`, `applicable_for(context/object)`, deterministic default resolution (explicit > context/default mapping > fallback); a view-local reversible `set_representation` command factory: `Command(name="set_representation", scope=VIEW_LOCAL, reversible=True, payload={"placement_id": ..., "representation_id": ...})`.

- [ ] **Step 1: Write the failing registry/contract tests**

```python
from workspace_core.commands import CommandScope
from workspace_core.representations import RepresentationRegistry, RepresentationSpec


def test_registry_resolves_applicable_and_default_deterministically():
    reg = RepresentationRegistry()
    fallback = RepresentationSpec(id="fallback", label="Card", applicable=lambda obj: True, priority=0)
    note = RepresentationSpec(id="virtual_note", label="Virtual note", applicable=lambda obj: getattr(obj, "kind", None) == "note", priority=10)
    reg.register(fallback)
    reg.register(note)
    obj = type("O", (), {"kind": "note"})()
    ids = [s.id for s in reg.applicable_for(obj)]
    assert "virtual_note" in ids and "fallback" in ids
    assert reg.resolve_default(obj).id == "virtual_note"
    assert reg.resolve_default(type("O", (), {"kind": "other"})()).id == "fallback"


def test_set_representation_action_produces_view_local_reversible_command():
    reg = RepresentationRegistry()
    fallback = RepresentationSpec(id="fallback", label="Card", applicable=lambda obj: True)
    reg.register(fallback)
    cmd = reg.set_representation_command(placement_id="p1", representation_id="fallback")
    assert cmd.name == "set_representation" and cmd.scope == CommandScope.VIEW_LOCAL and cmd.reversible is True
    assert cmd.payload == {"placement_id": "p1", "representation_id": "fallback"}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_core_representations.py -v`  
Expected: FAIL (module/symbols missing).

- [ ] **Step 3: Implement minimal contracts and registry**

Implement `RepresentationSpec`, `ActionDescriptor`/action helpers as needed, `RepresentationRegistry`, and `set_representation_command`/factory in `workspace_core.representations`. Keep pure (no DPG, no filesystem I/O). Use plain-English comments.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_core_representations.py -v`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_core/representations.py hypergraph-easy-library/tests/unit/test_workspace_core_representations.py
git commit -m "feat(workspace-core): add representation contracts and registry"
```

### Task 2: Scene/state support for representations and `set_representation` command

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/scene.py`
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py` (`SceneState._apply_command`)
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py`
- Create: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py`

**Interfaces:**
- Consumes: `workspace_core.commands.Command`.
- Produces: `SceneCard` carries `representation_id` (default `"fallback"` or resolved), and fields to distinguish durable virtual notes from ephemeral helpers (e.g. `ephemeral: bool = False`) plus minimal note/view data as needed (e.g. `note_text`); `SceneState._apply_command` handles `set_representation` by updating the target card’s `representation_id` and returns `True`; dispatcher can commit it.

- [ ] **Step 1: Write the failing scene/command-apply tests**

```python
from workspace_core.commands import Command, CommandScope
from workspace_core.dispatcher import Dispatcher
from workspace_core.history import History
from workspace_shell_dpg.adapter_dpg import SceneState
from workspace_shell_dpg.scene import Scene, SceneCard


def test_scene_card_tracks_representation_and_ephemeral_flag():
    card = SceneCard(placement_id="n1", x=0, y=0, w=100, h=50, label="Note", kind="note", representation_id="virtual_note")
    assert card.representation_id == "virtual_note"
    assert card.ephemeral is False


def test_set_representation_command_updates_card_via_dispatcher():
    scene = Scene(cards=[SceneCard("p1", 0, 0, 100, 50, label="A", kind="note", representation_id="fallback")])
    dispatcher = Dispatcher(SceneState(scene), history=History())
    cmd = Command(name="set_representation", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={"placement_id": "p1", "representation_id": "virtual_note"})
    result = dispatcher.dispatch(cmd)
    assert result.ok is True
    assert scene.card_by_id("p1").representation_id == "virtual_note"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_scene.py tests/unit/test_workspace_shell_dpg_representations.py -v`  
Expected: FAIL.

- [ ] **Step 3: Implement minimal scene and command-apply support**

Extend `SceneCard`/`Scene` with `representation_id`, `ephemeral`, and minimal durable note fields (names decided in implementation but consistent). Extend `SceneState._apply_command` to handle `set_representation` payload `placement_id`/`representation_id`. Keep plain-English comments and no direct DPG coupling in pure data.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_scene.py tests/unit/test_workspace_shell_dpg_representations.py -v`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/scene.py hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py
git commit -m "feat(workspace-shell-dpg): support representation state and set_representation command"
```

### Task 3: Menu model and concrete representations (Fallback + Virtual note)

**Files:**
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/menu.py`
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py`
- Modify: `hypergraph-easy-library/src/workspace_core/representations.py` (only if menu-model data types belong there; prefer pure placement consistent with dependencies)
- Test: `hypergraph-easy-library/tests/unit/test_workspace_core_representations.py` (extend) and/or `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py`

**Interfaces:**
- Consumes: registry, target object/card context.
- Produces: pure menu model (sections/items/submenus) including “Represent as…” populated from applicable representations for the target and an “Inspect” action/item; concrete `fallback` and `virtual_note` `RepresentationSpec` registrations/defaults for the shell; deterministic resolution for note-kind durable objects.

- [ ] **Step 1: Write the failing menu/representation tests**

```python
from workspace_shell_dpg.menu import build_context_menu
from workspace_shell_dpg.representation_defaults import default_registry
from workspace_shell_dpg.scene import SceneCard


def test_context_menu_lists_represent_as_and_inspect_for_card():
    card = SceneCard("n1", 0, 0, 100, 50, label="Note", kind="note", representation_id="fallback")
    model = build_context_menu(target=card, registry=default_registry())
    labels = [item.label for item in model.items]
    assert "Represent as..." in labels
    assert "Inspect" in labels
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_representations.py tests/unit/test_workspace_core_representations.py -v`  
Expected: FAIL.

- [ ] **Step 3: Implement menu model and default representations**

Implement toolkit-neutral menu model data and `build_context_menu` (pure). Implement/register `fallback` and `virtual_note` specs in `representation_defaults.py` with applicability/priority consistent with design. Use plain-English comments.

- [ ] **Step 4: Run tests to verify they pass**

Run same command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/menu.py hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py hypergraph-easy-library/src/workspace_core/representations.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py hypergraph-easy-library/tests/unit/test_workspace_core_representations.py
git commit -m "feat(workspace-shell-dpg): add menu model and fallback/virtual note representations"
```

### Task 4: `.canvas` persistence for durable virtual notes (and ephemeral exclusion)

**Files:**
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/persistence.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py`

**Interfaces:**
- Consumes: `Scene`/`SceneCard` state (placements, representation ids, durable virtual note data, `ephemeral` flag), canvas folder `Path`.
- Produces: `save_shell_canvas(folder, scene)` writing `.canvas/shell_canvas.json` (versioned, e.g. `{"version": 1, "cards": [...]}`) atomically (temp file in sidecar + `os.replace`), persisting only non-ephemeral durable objects/notes; `load_shell_canvas(folder) -> Scene` (or equivalent) restoring saved virtual notes/placements/representation state, returning an empty/default scene when absent. Must not write ephemeral objects.

- [ ] **Step 1: Write the failing persistence tests**

```python
from pathlib import Path

from workspace_shell_dpg.persistence import load_shell_canvas, save_shell_canvas
from workspace_shell_dpg.scene import Scene, SceneCard


def test_virtual_note_round_trips_through_canvas_sidecar(tmp_path: Path):
    scene = Scene(cards=[
        SceneCard("n1", 10, 20, 160, 80, label="Note", kind="note", representation_id="virtual_note", ephemeral=False),
    ])
    save_shell_canvas(tmp_path, scene)
    loaded = load_shell_canvas(tmp_path)
    assert len(loaded.cards) == 1
    c = loaded.cards[0]
    assert c.placement_id == "n1" and c.representation_id == "virtual_note" and c.ephemeral is False


def test_ephemeral_objects_are_not_persisted(tmp_path: Path):
    scene = Scene(cards=[
        SceneCard("e1", 0, 0, 100, 50, label="Temp", kind="note", representation_id="virtual_note", ephemeral=True),
        SceneCard("n1", 1, 2, 100, 50, label="Durable", kind="note", representation_id="virtual_note", ephemeral=False),
    ])
    save_shell_canvas(tmp_path, scene)
    loaded = load_shell_canvas(tmp_path)
    ids = [c.placement_id for c in loaded.cards]
    assert "e1" not in ids and "n1" in ids
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_persistence.py -v`  
Expected: FAIL.

- [ ] **Step 3: Implement minimal atomic persistence**

Implement save/load for `.canvas/shell_canvas.json` with versioning and atomic replace; serialize only non-ephemeral cards/notes with placement/representation/label/kind and durable note fields. Keep format simple and extensible. Add plain-English comments.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_shell_dpg_persistence.py -v`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/persistence.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py
git commit -m "feat(workspace-shell-dpg): persist durable virtual notes in .canvas"
```

### Task 5: Wire DPG adapter menu, Inspect, and persistence

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py`
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/__main__.py` (if entry behavior changes)
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/__init__.py` (minimal exports if needed)
- Test: existing shell unit tests remain green (no mandatory headless DPG GUI test)

**Interfaces:**
- Consumes: `build_context_menu`, `default_registry`, `persistence.save_shell_canvas/load_shell_canvas`, `Dispatcher`, `SceneState`.
- Produces: right-click builds and shows menu from model (target card: “Represent as…” submenu dispatching `set_representation` via `Dispatcher`, and “Inspect” showing read-only info from model/card data); canvas open loads persisted virtual notes into scene (merging/initializing demo state as specified), and committed changes that affect persisted durable state trigger save (policy/flow kept simple and consistent with atomic persistence). Ephemeral objects, if any, are excluded from saves.

- [ ] **Step 1: Implement adapter/menu/inspect/persistence wiring**

Replace placeholder menu with model-driven rendering. Dispatch representation commands through `dispatcher.dispatch(...)` and redraw on success. Implement Inspect as a simple read-only popup/window/text sourced from card fields (id, kind, representation, position/label). Load persisted shell canvas on startup for the chosen folder and save after committed durable changes (e.g. move/set_representation) as appropriate. Keep DPG code thin.

- [ ] **Step 2: Run pure unit tests**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_core_representations.py tests/unit/test_workspace_shell_dpg_scene.py tests/unit/test_workspace_shell_dpg_representations.py tests/unit/test_workspace_shell_dpg_persistence.py tests/unit/test_workspace_shell_dpg_camera.py tests/unit/test_workspace_shell_dpg_hittest.py tests/unit/test_workspace_shell_dpg_gestures.py -v`  
Expected: PASS.

- [ ] **Step 3: Manual smoke (when display available)**

Run: `cd hypergraph-easy-library && ../.venv/bin/python -m workspace_shell_dpg`  
Verify: right-click card shows “Represent as…” with Fallback/Virtual note and “Inspect”; switching representation updates rendering/state via command; durable virtual note survives restart via `.canvas/shell_canvas.json`; ephemeral (if demonstrated) not saved. Record that GUI smoke is manual/headless-limited.

- [ ] **Step 4: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg
git commit -m "feat(workspace-shell-dpg): wire representation menu, inspect, and .canvas persistence"
```

### Task 6: Tutorial — extending the editor/shell with a new representation

**Files:**
- Create: `docs/tutorials/extending-representations.md`
- Test: N/A (documentation; keep accurate to implemented APIs)

**Interfaces:**
- Produces: a short, practical tutorial showing how to extend the editor/shell: define a `RepresentationSpec`, register it in the registry, add actions/menu items mapped to `workspace_core` commands dispatched via `Dispatcher`, render/reflect view hints in the drawlist shell, and persist durable note/object state in `.canvas` when applicable (and how ephemeral helpers differ). Use the Fallback and Virtual note thin-slice implementations as the worked example with file pointers.

- [ ] **Step 1: Write the tutorial**

Cover: where contracts live, how to create/register a spec, how “Represent as…” and actions become commands, how `SceneState`/persistence handle state, and a minimal worked example aligned with the code.

- [ ] **Step 2: Verify references**

Run: `rg -n "fallback|virtual_note|set_representation|Represent as" docs/tutorials/extending-representations.md hypergraph-easy-library/src/workspace_core/representations.py hypergraph-easy-library/src/workspace_shell_dpg` to ensure tutorial names match implementation.

- [ ] **Step 3: Commit**

```bash
git add docs/tutorials/extending-representations.md
git commit -m "docs(tutorial): add guide for extending representations"
```

### Task 7: Verification, exports, and handoff

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_core/__init__.py`, `hypergraph-easy-library/src/workspace_shell_dpg/__init__.py` (minimal exports if valuable)
- Test: full baselines

**Interfaces:**
- Produces: stable minimal imports for representation/persistence helpers used by the shell; clean verification state for follow-on (full step-03 representations, step-04 portals/overlays, step-06 migration).

- [ ] **Step 1: Run unit and full baselines**

Run: `./tasks.sh test-unit` and `./tasks.sh test` (from repo root as appropriate).  
Expected: new and existing relevant tests PASS; report any pre-existing unrelated failures unchanged.

- [ ] **Step 2: Verify no node_editor usage and no pure-module DPG imports**

Run: `rg -n "node_editor|get_selected_nodes|add_node\\(|mvNode" hypergraph-easy-library/src/workspace_shell_dpg` (expect none).  
Run: a quick import-boundary check that `workspace_core.representations` and shell pure modules (e.g. menu/persistence/representation defaults as applicable) do not import `dearpygui` at import time.

- [ ] **Step 3: Commit**

```bash
git add hypergraph-easy-library/src/workspace_core hypergraph-easy-library/src/workspace_shell_dpg hypergraph-easy-library/tests/unit docs/tutorials docs/superpowers/plans
git commit -m "chore(plan-3): finalize representation foundation verification"
```

## Self-Review Notes (planner)

- **Spec coverage:** covers approved thin slice — contracts/registry/action→command, menu model & DPG wiring, Fallback + Virtual note, `set_representation` via dispatcher, virtual-note `.canvas` persistence (atomic, versioned sidecar) with ephemeral exclusion, and extension tutorial. Defers real filesystem-backed representations, full legacy migration, portals, named relations, file ops per spec.
- **Placement choices:** pure contracts/menu in `workspace_core.representations` and/or pure shell helpers to keep toolkit-neutral; concrete defaults/menu building placed to respect dependency direction (shell may depend on core, not vice versa). Persistence in shell module operating on scene/canvas folder.
- **Reversibility:** `set_representation` declared reversible view-local command; exact undo payload strategy (e.g. capturing previous representation) to be finalized in implementation consistent with `History`/dispatcher expectations while keeping behavior correct.
- **Demo/load behavior:** shell loads persisted virtual notes from `.canvas/shell_canvas.json` for its canvas folder; merge with demo cards (if any) must not duplicate durable objects and must preserve explicit representation choices.
- **Type/command consistency:** command name `set_representation`, payload keys `placement_id`/`representation_id`, and `SceneCard` fields (`representation_id`, `ephemeral`, durable note fields) must be consistent across tests, dispatcher apply, persistence, and adapter.