# Canvas/Portal Placeholder — Nested Canvas/Portal Scaffolding Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add model/persistence-only scaffolding for nested canvases/portals (CanvasDocument/source identity, portal/projection and proxy/reference records, mutability/mode placeholders) with end-to-end core contracts and a v3 shell-persistence envelope that round-trips them — with no UI, no navigation, and no renderer changes.

**Architecture:** Introduce explicit pure contracts in `workspace_core` aligned to step-04 (CanvasDocument, portal/projection, proxy/reference, placeholders). Extend `workspace_shell_dpg` persistence to a v3 envelope (`canvas`, `cards`, `portals`, `proxies`) with v1/v2 normalization and non-lossy v3 round-trip. Thread loaded portals/proxies/document through shell load/save flow (e.g. a loaded data container) so they persist unchanged even though the renderer/commands ignore them. Keep all new pure modules DPG-free; no `node_editor` usage.

**Tech Stack:** Python 3.13, pytest, existing `workspace_core` (Command/Dispatcher/History/ids/structure/state), `workspace_shell_dpg` (Scene/adapter/folder_scene/persistence). No new runtime deps.

**Spec:** `docs/superpowers/specs/2026-11-12-canvas-portal-scaffolding-design.md`

## Global Constraints

- **Model/persistence only:** no portal frame rendering, enter/open-in-place, breadcrumbs, proxy resolution/mirroring, mutability enforcement/gates UI, cycle detection, copy-on-write, or new `Dispatcher` commands/menu actions for portals. No filesystem behavior changes.
- **Boundaries:** pure modules (`workspace_core`, and `workspace_shell_dpg` helpers) must not import `dearpygui`. No `node_editor` APIs in `workspace_shell_dpg`.
- **Persistence:** bump sidecar to **v3**; always write v3. Support reading **v1, v2, v3** with normalization. `cards` remain durable-only; ephemeral helpers never persisted/resurrected. Existing v1/v2 card behavior and file-backed cards must keep loading/saving correctly.
- **Contracts:** explicit distinctness — portal/projection and proxy/reference records are distinct from local cards and from each other. `mode` (`"enter" | "open_in_place"`) and `mutability` are metadata/placeholders only, unenforced. Nesting representable via target refs; no cycle guards.
- **Behavior unchanged:** renderer/draw path continues to use existing card/object set only. All committed mutations still go through `workspace_core.Dispatcher` where applicable (none added here).
- **Comments & style:** plain-English comment above every function and above non-obvious logical steps; keep accurate. Conventional commits. Run `./tasks.sh test` before finishing.

## Review Focus

- **V1/V2 backward compat:** loading a v1 or v2 sidecar must preserve all existing cards/virtual notes/file-backed view state exactly as before, synthesize a minimal `canvas` document for the folder-backed canvas, and produce empty `portals`/`proxies` with no behavior change. → Task 2 tests for v1/v2 normalization.
- **V3 round-trip non-lossy:** saving then loading v3 must return equivalent `canvas`, all `cards`, all `portals`, and all `proxies` with placeholder fields (`mode`, `mutability`, target refs, local placement/view where present) preserved. → Task 2 round-trip tests.
- **Distinct types/sections:** portal/projection and proxy/reference records are stored in their own typed sections (`portals`, `proxies`) distinct from `cards`; no conflation in load/save. → Task 2 structure tests.
- **Renderer isolation:** no changes to rendering code paths that would draw portals/proxies or change card behavior; existing card persistence/representation behavior unchanged. → Task 3 integration checks/tests.
- **Purity/boundaries:** new core types and pure shell helpers contain no `dearpygui` imports and no `node_editor` references. → verification in Task 4.

---

## File Structure

- **Create (core):** `hypergraph-easy-library/src/workspace_core/canvas.py` — pure dataclasses/contracts for `CanvasDocument`, portal/projection placements, proxy/reference placeholders, mutability/mode types/constants (DPG-free).
- **Modify (core):** `hypergraph-easy-library/src/workspace_core/structure.py` (or keep compatible) — ensure compatibility with new concepts if needed; prefer adding new types in `canvas.py` to avoid breaking existing `ProxyPlacement` usage. `workspace_core/__init__.py` may export new symbols if consistent.
- **Create (shell):** `hypergraph-easy-library/src/workspace_shell_dpg/canvas_state.py` (or equivalent) — in-memory container for loaded/saved shell canvas data (canvas doc, scene/cards, portals, proxies) and helpers to keep it round-trippable (pure, no DPG).
- **Modify (shell):** `hypergraph-easy-library/src/workspace_shell_dpg/persistence.py` — bump `VERSION` to `3`, expand `SUPPORTED_VERSIONS` to `(1,2,3)`, implement v1/v2 normalization to envelope shape, read/write `canvas`/`portals`/`proxies`, preserve all sections losslessly in v3.
- **Modify (shell):** `hypergraph-easy-library/src/workspace_shell_dpg/scene.py` — only if needed to support carrying/attaching canvas doc/portals/proxies without changing card behavior (keep minimal; prefer container approach).
- **Modify (shell):** `hypergraph-easy-library/src/workspace_shell_dpg/folder_scene.py`, `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py` — update load/save/integration to use new envelope/container while keeping behavior unchanged and not rendering new sections.
- **Modify (shell):** `hypergraph-easy-library/src/workspace_shell_dpg/__init__.py` — export new helpers/symbols only if necessary and consistent.
- **Tests:**
  - Create: `hypergraph-easy-library/tests/unit/test_workspace_core_canvas.py`
  - Modify/Create: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py` (add v3 round-trip and v1/v2 normalization tests)
  - Modify: any tests that call `load_shell_canvas`/`save_shell_canvas` to use the new API shape if signatures change (keep minimal and explicit).

## Interfaces & conventions

- **Core ids/refs:** reuse `workspace_core.ids` (`CanvasId`, `ElementId`, `PlacementId`, `SourceRef`) and `new_id()`.
- **Mode hint:** string/enum value `"enter" | "open_in_place"` (metadata only).
- **Mutability placeholder default:** e.g. `"read_only_linked"` when applicable (unenforced).
- **Shell persistence:** `VERSION = 3`, `SUPPORTED_VERSIONS = (1, 2, 3)`. Always write v3. Missing `portals`/`proxies` → treat as `[]`. v1/v2 produce synthesized `canvas` for folder-backed context.
- **API shape:** introduce a loaded container (e.g. `ShellCanvasData`/`LoadedShellCanvas`) holding `canvas` (doc or None/minimal), `scene` (Scene of cards), `portals` (list), `proxies` (list). Update `load_shell_canvas` to return this container (or equivalent) and update `save_shell_canvas` to accept it (preserving current callers' behavior by updating them in this slice). If the codebase prefers, also provide helpers, but this plan specifies the required behavior and tests will pin it.

---

### Task 1: Add pure core contracts for canvas/portal/proxy scaffolding

**Files:**
- Create: `hypergraph-easy-library/src/workspace_core/canvas.py`
- Modify (optional): `hypergraph-easy-library/src/workspace_core/__init__.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_core_canvas.py`

**Interfaces (produces):**
- `class CanvasDocument` (dataclass): fields sufficient for source/home canvas identity (e.g. `canvas_id: CanvasId|str`, `source` ref/descriptor, `title: str = ""`, `extensions: dict | None = None`) with plain-English comments.
- `class PortalPlacement` (dataclass): distinct from cards/proxies, e.g. `placement_id`, `target` (canvas/source ref), `x,y,w,h` or view rect placeholders, `mode: str = "open_in_place"` (hint `"enter"|"open_in_place"`), `view_state: dict | None = None`, `mutability: str | None = "read_only_linked"`, `extensions: dict | None = None`.
- `class ProxyReference` (dataclass): distinct placeholder, e.g. `placement_id`, `target` (`SourceRef`/ref), optional `label`, local placement placeholders optional, `mutability: str | None = "read_only_linked"`, `extensions: dict | None = None`.
- Constants/helpers as needed (e.g. `PORTAL_MODE_ENTER`, `PORTAL_MODE_OPEN_IN_PLACE`) — pure, no DPG/import side effects.

**Behavior:** all constructs serializable conceptually (plain values/dicts), no behavior/enforcement methods added.

- [ ] **Step 1: Write failing core tests**

Create `hypergraph-easy-library/tests/unit/test_workspace_core_canvas.py`:
- `test_canvas_document_fields_exist()` — construct `CanvasDocument` with canvas_id/source, check defaults/extensions.
- `test_portal_placement_distinct_and_has_mode_and_mutability_placeholder()` — construct `PortalPlacement` with target ref and `mode in {"enter","open_in_place"}`, has mutability placeholder (unenforced).
- `test_proxy_reference_distinct_from_portal()` — construct `ProxyReference` with source/target ref, not a `PortalPlacement`, distinct fields.
- `test_core_canvas_module_has_no_dearpygui_imports()` — import module and assert no dearpygui imported (or scan source).

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_core_canvas.py -v`  
Expected: FAIL (module missing)

- [ ] **Step 2: Implement `workspace_core/canvas.py`**

Create the module with dataclasses and minimal constants as above. Add plain-English comments above each class/function. Ensure no `dearpygui` imports.

- [ ] **Step 3: Run tests to verify pass**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_core_canvas.py -v`  
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add hypergraph-easy-library/src/workspace_core/canvas.py hypergraph-easy-library/tests/unit/test_workspace_core_canvas.py
git commit -m "feat(core): add canvas/portal/proxy scaffold contracts"
```

---

### Task 2: Implement v3 envelope persistence with v1/v2 normalization and round-trip

**Files:**
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/canvas_state.py`
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/persistence.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py`

**Interfaces (produces):**
- `class ShellCanvasData` (or `LoadedShellCanvas`) in `workspace_shell_dpg.canvas_state`: holds `canvas` (document/minimal or dict/model), `scene: Scene` (cards only, renderer-compatible), `portals: list`, `proxies: list`. Pure, DPG-free.
- `load_shell_canvas(folder: Path) -> ShellCanvasData` (or equivalent; update all call sites in this slice) loads v1/v2/v3, normalizes, never resurrects ephemeral.
- `save_shell_canvas(folder: Path, data: ShellCanvasData | ...) -> None` always writes v3 envelope with `canvas`, `cards` (from scene durable), `portals`, `proxies` atomically (tempfile + `os.replace`), round-trips losslessly.

**Behavior:** 
- v1: no `canvas`/`portals`/`proxies` → synthesize minimal `canvas` (from folder context as appropriate), `portals=[]`, `proxies=[]`, cards loaded as before.
- v2: same normalization if missing new sections.
- v3: load/save all sections losslessly.
- Always write version `3`.

- [ ] **Step 1: Add failing persistence tests**

Append to `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py` (use existing patterns):
- `test_loads_version_1_normalizes_to_canvas_and_empty_portals_proxies(tmp_path: Path)` — write v1 fixture (like existing v1 test), load, assert cards intact, loaded has canvas present (minimal), portals/proxies empty lists.
- `test_loads_version_2_normalizes_to_canvas_and_empty_portals_proxies(tmp_path: Path)` — write v2 with `cards` only, load normalizes.
- `test_v3_round_trip_canvas_portals_proxies_lossless(tmp_path: Path)` — build `ShellCanvasData` with a `canvas` doc, one card, one portal record (with `mode`, `mutability`, target/ref, placement), one proxy record; save; load; assert equality/non-lossy (all fields preserved), version written is 3.
- `test_save_always_writes_version_3(tmp_path: Path)` — save any data, read document version == 3.

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py -v`  
Expected: FAIL for new tests (implementation missing/new API)

- [ ] **Step 2: Create `canvas_state.py` container**

Add pure dataclass/container holding `canvas`, `scene`, `portals`, `proxies` with clear comments; no DPG imports.

- [ ] **Step 3: Update `persistence.py` for v3 envelope and normalization**

- Bump `VERSION = 3`, `SUPPORTED_VERSIONS = (1, 2, 3)`.
- Implement serialization for cards (unchanged meaning), plus `canvas`, `portals`, `proxies` (plain dict/JSON-safe). Synthesize minimal `canvas` when loading v1/v2 or missing (use folder/path context available at load time).
- Normalize missing sections to `[]`. Never resurrect ephemeral. Atomic write (tempfile + os.replace) as before.
- Update `load_shell_canvas`/`save_shell_canvas` to use `ShellCanvasData` (update internal logic). Keep behavior correct for all versions.

- [ ] **Step 4: Run persistence tests to verify pass**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py -v`  
Expected: PASS (all old + new tests)

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/canvas_state.py hypergraph-easy-library/src/workspace_shell_dpg/persistence.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py
git commit -m "feat(shell): add v3 canvas envelope with portals/proxies and v1/v2 normalization"
```

---

### Task 3: Wire load/save into shell flow (preserve round-trip, no UI/render changes)

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/folder_scene.py`
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py`
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/__init__.py` (exports if needed)
- Modify: affected tests (update to new API where they call load/save directly)

**Interfaces:**
- `build_folder_scene` continues to merge folder listing with saved **cards/view state** (behavior unchanged). It may accept/ignore portals/proxies or work with `ShellCanvasData.scene`; no rendering of portals/proxies added.
- `initial_scene` uses the new load path and returns a `Scene` compatible with current renderer (cards only). If needed to preserve portals/proxies in memory, store them in adapter state (e.g. `state["canvas_doc"]`, `state["portals"]`, `state["proxies"]`) without changing draw calls.
- `save_shell_canvas` called from adapter writes full `ShellCanvasData` back (including loaded portals/proxies unchanged) so round-trip is preserved.

**Behavior:** no new UI elements, no commands added, drawlist unchanged.

- [ ] **Step 1: Update call sites to use `ShellCanvasData`**

In `adapter_dpg.py`: `initial_scene` loads via updated `load_shell_canvas` and extracts `data.scene` for building/returning the scene; store `data.canvas`, `data.portals`, `data.proxies` on `state` (or keep in scope) so they can be passed back on save.
In `folder_scene.py`: keep existing behavior (work with `Scene` of cards). If signature needs adjustment to be compatible with new loaded type, do minimally and explicitly.
Update `__init__.py` exports if new types need to be accessible (add only if used/imported).

- [ ] **Step 2: Update save path to round-trip portals/proxies**

In `adapter_dpg.py` (where `save_shell_canvas(state["folder"], scene)` is called), construct/pass `ShellCanvasData` containing current `scene`, `state["canvas_doc"]`, `state["portals"]`, `state["proxies"]` so portal/proxy records loaded earlier are written back unchanged.

- [ ] **Step 3: Update tests affected by API change**

Update any unit tests that assumed `load_shell_canvas` returns a `Scene` directly to use `loaded.scene` or the new container. Keep test intent unchanged.

- [ ] **Step 4: Run full related test suites**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_folder_scene.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_adapter_smoke.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py hypergraph-easy-library/src/workspace_shell_dpg/folder_scene.py hypergraph-easy-library/src/workspace_shell_dpg/__init__.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py
git commit -m "feat(shell): wire canvas/portal/proxy envelope into load/save flow"
```

---

### Task 4: Verification, coupling checks, docs/state alignment, and cleanup

**Files:**
- Modify (if needed): `docs/tutorials/extending-representations.md` (only if must clarify placeholders; prefer no changes if not necessary)
- Modify: `PROJECT_STATE.md`, `NEXT_STEPS.md`
- Create: `work_logs/YYYY-MM-DD_HH-MM_canvas-portal-scaffolding.md`

**Verification:**
- Run full suite: `./tasks.sh test` → all green.
- Coupling/purity checks:
  - `rg -n "import dearpygui|from dearpygui" hypergraph-easy-library/src/workspace_core hypergraph-easy-library/src/workspace_shell_dpg/canvas.py hypergraph-easy-library/src/workspace_shell_dpg/canvas_state.py` → no matches.
  - `rg -n "node_editor" hypergraph-easy-library/src/workspace_shell_dpg` → no matches.
- Confirm no UI/commands added for portals; renderer unchanged.

**Updates:** record scaffolding completion (model/persistence only), note v3 envelope + core contracts added, list deferred (rendering/navigation/resolution/enforcement/cycle guards). Update NEXT_STEPS to point to next slice as appropriate.

- [ ] **Step 1: Run full verification**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && ./tasks.sh test`  
Expected: all tests pass.

- [ ] **Step 2: Run coupling checks**

Run:
```bash
cd /home/kris/00___Castle/07__WorkShops/hypergraph && \
rg -n "import dearpygui|from dearpygui" hypergraph-easy-library/src/workspace_core hypergraph-easy-library/src/workspace_shell_dpg/canvas.py hypergraph-easy-library/src/workspace_shell_dpg/canvas_state.py 2>&1; \
echo "---"; \
rg -n "node_editor" hypergraph-easy-library/src/workspace_shell_dpg 2>&1
```
Expected: no matches.

- [ ] **Step 3: Update docs/state/log**

Update `PROJECT_STATE.md` and `NEXT_STEPS.md` with scaffolding completion and deferred items. Create work log `work_logs/$(date +%Y-%m-%d_%H-%M)_canvas-portal-scaffolding.md` summarizing contracts, v3 envelope, normalization/round-trip, tests, and scope (no UI).

- [ ] **Step 4: Commit**

```bash
git add PROJECT_STATE.md NEXT_STEPS.md work_logs/ docs/tutorials/extending-representations.md 2>&1 | true
git add -A
git commit -m "docs: record canvas/portal scaffolding (model+persistence)"
```

---

## Self-Review (done against spec)

1. **Spec coverage:** all minimum concepts from design (CanvasDocument, portal/projection, proxy/reference, mutability/mode placeholders, nesting representable, no guards) covered by Task 1 and represented in v3 by Task 2; persistence round-trip/normalization covered; integration/wiring Task 3; verification Task 4. Out of scope explicitly called out.
2. **Step granularity:** each task has bite-sized checkbox steps with exact commands/expectations; no large code blocks of full bodies, just interfaces/signatures/behaviors and test steps.
3. **Type consistency:** names align across tasks (`ShellCanvasData`, `CanvasDocument`, `PortalPlacement`, `ProxyReference`, `load_shell_canvas`/`save_shell_canvas` updated consistently).
4. **Review Focus:** all five items addressed by task tests/checks.
5. **Proportion:** plan is proportional to scaffolding slice (not a transcript); keeps changes minimal and additive.

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-11-12-canvas-portal-scaffolding.md`.  

**Plan review question:** Does this plan capture what you want for the model/persistence-only scaffolding (approach B, v3 envelope with v1/v2 normalization, core contracts, no UI/commands/rendering)?  

**Execution approach:** I recommend **Subagent-driven development** (fresh subagent per task + task reviews + whole-branch review at end) because this touches persistence API boundaries and core contracts used across modules — worth independent verification.  

Which approach do you prefer: **subagent-driven** or **native**? (Reply with choice; if subagent-driven I’ll start with Task 1 via `subagent-driven-development`.)  
