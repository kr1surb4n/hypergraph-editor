# Plan 1 — Foundation Core + Command/Control Seam Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create a new, testable `workspace_core` package/namespace that coexists with the legacy app and provides minimal core contracts (identity, attributes, structure/proxy/grouping/note primitives) plus a unified command dispatcher with policy and undo/redo-ready history seams, without adding a DPG UI.

**Architecture:** Strangler redesign foundation (Approach 2). Keep `hypergraph_easy` and `editor/` working; add `workspace_core` as a separate namespace under `hypergraph-easy-library/src/workspace_core/` with pure-Python, UI-free modules composed by aggregation (attributes, structure, commands/policies/history). All mutations flow through commands; view-local vs shared-data/filesystem/external scope and reversibility are declared up front so undo/redo can be added safely later. Filesystem-first/file-explorer behavior is represented as contracts/policies, not implemented as destructive OS operations in this plan.

**Tech Stack:** Python 3.13, `dataclasses`, `typing`, `uuid`, `json`/serialization helpers only as needed, pytest (existing `hypergraph-easy-library` test setup via `./tasks.sh`).

**Spec:** `docs/superpowers/specs/redesign/00-overview.md`, `step-00-preparation.md`, `step-01-core-contracts.md`, `step-02-command-control.md`, `step-04-canvas-overlay-model.md` (contracts relevant to proxies/local grouping), `checklists.md`. Approved for planning by project owner (2026-11-09).

## Global Constraints

- Do not break or require changes to legacy `hypergraph_easy` or `editor/` behavior in this plan; `workspace_core` must coexist.
- No DearPyGUI/node_editor code and no UI event handlers in this plan.
- No production code outside the plan’s tasks; follow TDD (failing test → verify fail → minimal implementation → verify pass → commit).
- Use aggregation/separation: attribute, structure, command/policy/history concerns live in focused modules; avoid fat “do everything” classes.
- Every state mutation in `workspace_core` examples/APIs added here goes through command dispatch (no direct public mutation helpers that bypass policy/history seams).
- File/filesystem-first foundation scope: model path/contents/image/attributes/virtual-note capabilities as contracts/representations later; **do not implement destructive filesystem move/copy/link execution** in this plan.
- Filesystem mutation policy (for future commands): explicit enablement + unpleasant keyboard+mouse combination + confirmation/policy; filesystem/external commands audited distinctly and never faked as undoable. (UI gesture not implemented in this plan.)
- Undo/redo seam: commands declare scope (`view-local`, `shared-data`, `filesystem`, `external-side-effect`) and reversibility; local overlay/layout/presentation changes must never silently mutate shared source data.
- Persistence in this plan is limited to in-memory/document contracts/serialization helpers only where needed; full `.canvas` migration is Plan/later scope per Step 6. Use versioned JSON-friendly shapes and preserve unknown namespaced fields where helpers are added.
- Identity carry-over: stable IDs, source vs placement/proxy identity distinction, relative/path refs as needed; missing/unresolved references are kept/marked, never silently deleted.
- Do not add CRDT/op-log complexity; `hypergraph_easy.merge` remains legacy/unwired unless a task explicitly adds a tiny adapter seam with tests.
- Run targeted tests during tasks; before finishing the full plan run `./tasks.sh test-unit` (or project-agreed equivalent) and record baseline impact. Do not “fix” unrelated legacy failures.

## Review Focus

- **Linked read-only data path:** a proxy/overlay read resolves source data but view-local presentation/representation changes do not mutate source; attempts to mutate shared data without explicit enablement fail with a clear policy reason.
- **Missing/unresolved targets:** resolving or rendering metadata for a proxy/local grouping reference to a missing target preserves the reference/state and returns an unresolved marker/error; no silent deletion or crash.
- **Undo boundary metadata:** commands that look reversible still carry correct scope/reversibility (especially `filesystem`/`external-side-effect` marked non-reversible or compensatable), so a future undo stack cannot misapply them.
- **Direct mutation bypass:** core state objects cannot be “successfully” changed through a new public helper added by this plan without going through `Dispatcher.dispatch(...)`/command application path (guard by API shape/tests).
- **Legacy coexistence/import isolation:** importing `workspace_core` does not import DearPyGUI or mutate legacy `hypergraph_easy` module state; legacy tests still collect/run as before (or baseline failures unchanged).

---

## File Structure

Create a focused, UI-free core under the existing library source tree:

- Create: `hypergraph-easy-library/src/workspace_core/__init__.py` — package marker and small public exports only.
- Create: `hypergraph-easy-library/src/workspace_core/ids.py` — identity/address value types/helpers (element/source/placement IDs, refs).
- Create: `hypergraph-easy-library/src/workspace_core/attributes.py` — small attribute components (identity/presentation/view/data/visibility/mutability/provenance/extension aspects as minimal dataclasses/contracts).
- Create: `hypergraph-easy-library/src/workspace_core/structure.py` — structure records (placements, proxy refs, local grouping membership, virtual note/canvas-local object refs; relation stubs only if needed).
- Create: `hypergraph-easy-library/src/workspace_core/commands.py` — `Command`, `CommandResult`, `CommandContext`, scope/reversibility enums/constants.
- Create: `hypergraph-easy-library/src/workspace_core/policies.py` — mutability/policy checks (read-only linked data, source location immutable, filesystem/external gating decisions).
- Create: `hypergraph-easy-library/src/workspace_core/history.py` — history/undo seam (append entries, undo/redo stack interfaces or minimal in-memory implementation) without claiming filesystem compensation.
- Create: `hypergraph-easy-library/src/workspace_core/dispatcher.py` — central dispatch: validate/policy/apply/record/notify hooks.
- Create: `hypergraph-easy-library/src/workspace_core/state.py` — minimal workspace/canvas/document state container used by tests; mutation only through apply functions called by dispatcher.
- Test: `hypergraph-easy-library/tests/unit/test_workspace_core_import.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_core_ids.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_core_attributes.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_core_structure.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_core_commands.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_core_dispatcher.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_core_history.py`

Modify only if needed for test discovery/import paths (prefer no changes): `hypergraph-easy-library/pyproject.toml` pytest `pythonpath` already includes `src`; verify tests can import `workspace_core`.

### Task 1: Scaffold `workspace_core` namespace (coexisting)

**Files:**
- Create: `hypergraph-easy-library/src/workspace_core/__init__.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_core_import.py`

**Interfaces:**
- Consumes: existing pytest setup (`hypergraph-easy-library/pyproject.toml` `pythonpath = ["src", ".."]`).
- Produces: importable `workspace_core` package; `workspace_core.__all__` may be empty/minimal.

- [ ] **Step 1: Write the failing import/isolation test**

```python
import sys


def test_workspace_core_import_has_no_dpg_or_legacy_side_effects():
    before = set(sys.modules)
    import workspace_core  # noqa: F401

    assert "dearpygui" not in sys.modules
    assert "editor.window" not in sys.modules
    # legacy package may already be imported in environment; new package must not import it eagerly
    assert "workspace_core" in sys.modules
```

- [ ] **Step 2: Run test to verify it fails**

Run: `./tasks.sh test-unit -k workspace_core_import -v` (if `tasks.sh` passes args) or `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_core_import.py -v`  
Expected: FAIL with `ModuleNotFoundError: No module named 'workspace_core'` or similar.

- [ ] **Step 3: Implement minimal package scaffold**

Create `hypergraph-easy-library/src/workspace_core/__init__.py` with a plain-English module comment and minimal namespace (no eager imports of `dearpygui`, `editor`, or `hypergraph_easy`).

- [ ] **Step 4: Run test to verify it passes**

Run same command as Step 2.  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_core/__init__.py hypergraph-easy-library/tests/unit/test_workspace_core_import.py
git commit -m "feat(workspace-core): scaffold isolated core namespace"
```

### Task 2: Identity and reference contracts

**Files:**
- Create: `hypergraph-easy-library/src/workspace_core/ids.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_core_ids.py`

**Interfaces:**
- Consumes: stdlib `uuid`/typing.
- Produces: stable ID/reference types used by later tasks, e.g. `ElementId` (or `ObjectId`), `SourceRef`, `PlacementId`, `CanvasId`; helpers for parsing/creating IDs without filesystem access.

- [ ] **Step 1: Write failing tests for stable identity and source vs placement refs**

```python
from workspace_core.ids import CanvasId, ElementId, PlacementId, SourceRef


def test_ids_are_distinct_typed_values():
    eid = ElementId("e1")
    pid = PlacementId("p1")
    assert str(eid) != str(pid) or type(eid) is not type(pid)


def test_source_ref_keeps_target_identity_separate_from_placement():
    ref = SourceRef(canvas=CanvasId("c-src"), element=ElementId("e-src"))
    placement = PlacementId("place-1")
    assert ref.element == ElementId("e-src")
    assert placement == PlacementId("place-1")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_core_ids.py -v`  
Expected: FAIL (missing module/symbols).

- [ ] **Step 3: Implement minimal identity/ref types**

Add `ids.py` with focused, serializable-friendly value types (dataclasses or `NewType`/small classes; choose one style and keep consistent). Include plain-English comments. Do not add UI/persistence/filesystem behavior.

- [ ] **Step 4: Run test to verify it passes**

Run same command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_core/ids.py hypergraph-easy-library/tests/unit/test_workspace_core_ids.py
git commit -m "feat(workspace-core): add identity and reference contracts"
```

### Task 3: Attribute components and mutability flags

**Files:**
- Create: `hypergraph-easy-library/src/workspace_core/attributes.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_core_attributes.py`

**Interfaces:**
- Consumes: `workspace_core.ids` types.
- Produces: minimal attribute components, e.g. `PresentationAttrs`, `ViewAttrs`, `DataAttrs`, `MutabilityAttrs`, `ProvenanceAttrs`, `ExtensionAttrs` (exact minimal set for Plan 1) with defaults that preserve the overlay rule: linked data read-only by default.

- [ ] **Step 1: Write failing tests for local view attrs and read-only default**

```python
from workspace_core.attributes import MutabilityAttrs, PresentationAttrs, ViewAttrs


def test_presentation_and_view_are_local_view_state():
    p = PresentationAttrs(x=10, y=20, w=100, h=40)
    v = ViewAttrs(representation="path.name")
    assert (p.x, p.y) == (10, 20)
    assert v.representation == "path.name"


def test_mutability_defaults_linked_data_read_only():
    m = MutabilityAttrs()
    assert m.data_writable is False
    assert m.source_location_writable is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_core_attributes.py -v`  
Expected: FAIL.

- [ ] **Step 3: Implement minimal attribute components**

Create focused dataclasses/components with explicit fields/defaults and doc/comments. Keep them data-only; no command/persistence/rendering logic.

- [ ] **Step 4: Run test to verify it passes**

Run same command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_core/attributes.py hypergraph-easy-library/tests/unit/test_workspace_core_attributes.py
git commit -m "feat(workspace-core): add composable attribute contracts"
```

### Task 4: Structure contracts (proxy, local grouping, virtual note)

**Files:**
- Create: `hypergraph-easy-library/src/workspace_core/structure.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_core_structure.py`

**Interfaces:**
- Consumes: `ids`, `attributes`.
- Produces: structure records for Plan 1 scope: `ProxyPlacement`/proxy ref record, `LocalGrouping` (local-only, no source ref/file backing, visual hide/show membership semantics as data), `VirtualNote` (canvas-local, not filesystem file). Keep relation model as a stub/note only.

- [ ] **Step 1: Write failing tests for proxy vs local grouping semantics**

```python
from workspace_core.ids import CanvasId, ElementId, PlacementId, SourceRef
from workspace_core.structure import LocalGrouping, ProxyPlacement


def test_proxy_placement_targets_source_without_becoming_source():
    proxy = ProxyPlacement(
        placement=PlacementId("p1"),
        source=SourceRef(canvas=CanvasId("c1"), element=ElementId("e1")),
    )
    assert proxy.source.element == ElementId("e1")


def test_local_grouping_has_no_source_ref_and_can_hide_members_visually():
    group = LocalGrouping(group_id=ElementId("g1"), member_placements=[PlacementId("p1")], collapsed=True)
    assert group.source is None if hasattr(group, "source") else True
    assert group.collapsed is True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_core_structure.py -v`  
Expected: FAIL.

- [ ] **Step 3: Implement minimal structure records**

Add `structure.py` with explicit separation between projection/proxy records and local-only grouping. No filesystem operations.

- [ ] **Step 4: Run test to verify it passes**

Run same command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_core/structure.py hypergraph-easy-library/tests/unit/test_workspace_core_structure.py
git commit -m "feat(workspace-core): add proxy and local grouping structure contracts"
```

### Task 5: Command contracts and scope/reversibility metadata

**Files:**
- Create: `hypergraph-easy-library/src/workspace_core/commands.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_core_commands.py`

**Interfaces:**
- Consumes: stdlib typing/dataclasses/enums.
- Produces: `CommandScope` (`view-local`, `shared-data`, `filesystem`, `external-side-effect`), `Reversibility`/flags, `Command`, `CommandResult`, `CommandContext` (minimal). These are required by dispatcher/policy/history tasks.

- [ ] **Step 1: Write failing tests for scope/reversibility metadata**

```python
from workspace_core.commands import Command, CommandScope


def test_command_declares_scope_and_reversibility():
    cmd = Command(name="move_placement", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={"dx": 1})
    assert cmd.scope == CommandScope.VIEW_LOCAL
    assert cmd.reversible is True


def test_filesystem_command_is_not_implicitly_reversible():
    cmd = Command(name="move_file", scope=CommandScope.FILESYSTEM, reversible=False, payload={})
    assert cmd.scope == CommandScope.FILESYSTEM
    assert cmd.reversible is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_core_commands.py -v`  
Expected: FAIL.

- [ ] **Step 3: Implement command contracts**

Create `commands.py` with enums/constants and dataclasses. Keep payload generic/typed minimally; include actor/clock hooks as optional metadata fields if cheap, but do not build CRDT merge.

- [ ] **Step 4: Run test to verify it passes**

Run same command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_core/commands.py hypergraph-easy-library/tests/unit/test_workspace_core_commands.py
git commit -m "feat(workspace-core): add command scope and reversibility contracts"
```

### Task 6: Policies and minimal state container

**Files:**
- Create: `hypergraph-easy-library/src/workspace_core/policies.py`
- Create: `hypergraph-easy-library/src/workspace_core/state.py`
- Modify: tests as needed
- Test: `hypergraph-easy-library/tests/unit/test_workspace_core_dispatcher.py` (policy cases start here)

**Interfaces:**
- Consumes: `commands`, `attributes`, `structure`, `ids`.
- Produces: `PolicyDecision`/error types; `can_apply(command, context/state)` or equivalent; `WorkspaceState` minimal container with explicit apply helpers that are **package-internal/dispatcher-facing** (not public bypass API).

- [ ] **Step 1: Write failing tests for read-only linked data and missing target safety**

```python
from workspace_core.commands import Command, CommandScope
from workspace_core.dispatcher import Dispatcher
from workspace_core.state import WorkspaceState


def test_shared_data_write_is_blocked_when_read_only():
    state = WorkspaceState.with_read_only_proxy()
    dispatcher = Dispatcher(state)
    result = dispatcher.dispatch(Command(name="edit_source_data", scope=CommandScope.SHARED_DATA, reversible=True, payload={"text": "x"}))
    assert result.ok is False
    assert "read" in (result.reason or "").lower() or "writ" in (result.reason or "").lower()


def test_missing_target_resolution_is_safe():
    state = WorkspaceState.with_missing_proxy_target()
    value = state.resolve_proxy_data(state.missing_proxy_placement)
    assert value.unresolved is True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_core_dispatcher.py -v`  
Expected: FAIL.

- [ ] **Step 3: Implement minimal policy + state seams**

Implement `policies.py` and `state.py` with minimal behaviors required by tests. Keep mutation paths internal to dispatcher/state apply mechanisms. Missing targets must be marked unresolved; no deletion.

- [ ] **Step 4: Run test to verify it passes**

Run same command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_core/policies.py hypergraph-easy-library/src/workspace_core/state.py hypergraph-easy-library/tests/unit/test_workspace_core_dispatcher.py
git commit -m "feat(workspace-core): add mutability policies and safe state seams"
```

### Task 7: Dispatcher applies commands as the mutation path

**Files:**
- Create: `hypergraph-easy-library/src/workspace_core/dispatcher.py`
- Modify: `hypergraph-easy-library/src/workspace_core/state.py` (only to expose safe apply hooks)
- Test: `hypergraph-easy-library/tests/unit/test_workspace_core_dispatcher.py`

**Interfaces:**
- Consumes: `commands`, `policies`, `state`, `history` (history may be stubbed/injected).
- Produces: `Dispatcher.dispatch(command, context=None) -> CommandResult`; validates scope/policy, applies via state command application, records history hook.

- [ ] **Step 1: Write failing tests for dispatch success and no-bypass expectation**

```python
from workspace_core.commands import Command, CommandScope
from workspace_core.dispatcher import Dispatcher
from workspace_core.state import WorkspaceState


def test_dispatch_applies_view_local_move_and_records_history():
    state = WorkspaceState.with_single_placement(x=0, y=0)
    history = []
    dispatcher = Dispatcher(state, history_sink=history.append)
    result = dispatcher.dispatch(Command(name="move_placement", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={"dx": 5, "dy": 3}))
    assert result.ok is True
    assert state.placement_position() == (5, 3)
    assert history and history[-1].name == "move_placement"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_core_dispatcher.py -v`  
Expected: FAIL.

- [ ] **Step 3: Implement minimal dispatcher**

Implement dispatch flow: normalize/validate minimal command shape → policy check → apply → history/event hook → result. Keep it small and explicit.

- [ ] **Step 4: Run test to verify it passes**

Run same command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_core/dispatcher.py hypergraph-easy-library/src/workspace_core/state.py hypergraph-easy-library/tests/unit/test_workspace_core_dispatcher.py
git commit -m "feat(workspace-core): route mutations through dispatcher"
```

### Task 8: History/undo-redo seam (minimal, safe)

**Files:**
- Create: `hypergraph-easy-library/src/workspace_core/history.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_core_history.py`
- Modify: `hypergraph-easy-library/src/workspace_core/dispatcher.py` (integration hook)

**Interfaces:**
- Consumes: `commands`.
- Produces: `History`/stack seam that records applied reversible view-local/shared-data commands and refuses or marks non-undoable filesystem/external commands according to metadata; may implement minimal undo/redo for view-local commands only in this plan.

- [ ] **Step 1: Write failing tests for undo seam boundaries**

```python
from workspace_core.commands import Command, CommandScope
from workspace_core.history import History


def test_history_records_reversible_view_local_command():
    h = History()
    h.record(Command(name="move", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={}))
    assert h.can_undo() is True


def test_history_does_not_treat_filesystem_command_as_normal_undo():
    h = History()
    h.record(Command(name="move_file", scope=CommandScope.FILESYSTEM, reversible=False, payload={}))
    assert h.can_undo() is False
```

(Adjust assertions to the chosen minimal API, but keep the boundary semantics.)

- [ ] **Step 2: Run test to verify it fails**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_core_history.py -v`  
Expected: FAIL.

- [ ] **Step 3: Implement minimal history seam**

Implement safe history behavior; do not simulate filesystem undo. If full undo execution is deferred, provide explicit API (`record`, `can_undo`, `entries`, or `undo` for view-local only) with tests matching the implemented contract.

- [ ] **Step 4: Run test to verify it passes**

Run same command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_core/history.py hypergraph-easy-library/tests/unit/test_workspace_core_history.py hypergraph-easy-library/src/workspace_core/dispatcher.py
git commit -m "feat(workspace-core): add undo-redo history seam"
```

### Task 9: Public exports, docs note, and full verification

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_core/__init__.py` (small explicit exports)
- Create (optional): `hypergraph-easy-library/src/workspace_core/README.md` or docstring note — only if useful; avoid stale docs.
- Test: existing + new unit tests

**Interfaces:**
- Produces: stable minimal imports for Plan 2/3 (`ids`, `commands`, `dispatcher`, key attribute/structure types) without exposing internal bypass helpers.

- [ ] **Step 1: Write/adjust failing test for intended public imports (if needed)**

```python
from workspace_core import Dispatcher
from workspace_core.commands import Command, CommandScope
```

- [ ] **Step 2: Run targeted workspace_core tests**

Run: `cd hypergraph-easy-library && ../.venv/bin/pytest tests/unit/test_workspace_core_*.py -v`  
Expected: all PASS.

- [ ] **Step 3: Implement minimal exports**

Export only stable, intentional symbols from `__init__.py`.

- [ ] **Step 4: Run legacy baseline-sensitive checks**

Run: `./tasks.sh test-unit` (or at minimum legacy unit tests plus `workspace_core` tests).  
Expected: `workspace_core` tests PASS; any pre-existing legacy failures remain unchanged and are reported, not hidden.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_core hypergraph-easy-library/tests/unit/test_workspace_core_*.py
git commit -m "feat(workspace-core): finalize plan 1 core and command seam exports"
```

## Self-Review Notes (planner)

- Spec coverage: Plan 1 covers redesign Step 1/2 foundations (identity/attributes/structure contracts, command/dispatcher/policies/history seam), file/filesystem-first as non-destructive contracts, undo scope/reversibility, proxy/local grouping/virtual note, and strangler coexistence. It intentionally defers DPG drawlist canvas (Plan 2), representation UI (Plan 3), full `.canvas` migration and autosave/watchers, named relation UI, and real filesystem mutations.
- Type/name consistency: task interfaces name `workspace_core.*` modules and key symbols (`Command`, `CommandScope`, `CommandResult`, `Dispatcher`, `WorkspaceState`, `History`, `SourceRef`, `ProxyPlacement`, `LocalGrouping`); implementers must keep names stable or update all affected tasks/tests in the same commit.
- Review Focus: linked read-only data, missing/unresolved safety, undo boundary metadata, no-bypass mutation path, legacy coexistence/import isolation.
- Proportion: steps specify test names/assertions, signatures/module targets, and commands; bodies are left to implementers except trivial structural expectations.
