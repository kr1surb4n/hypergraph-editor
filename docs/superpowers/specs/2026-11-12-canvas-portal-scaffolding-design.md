# Canvas/Portal Placeholder — Nested Canvas/Portal Scaffolding (Design)

**Date:** 2026-11-12  
**Branch:** `secondary-main`  
**Status:** Approved (brainstorm) — model/persistence scaffolding only, no UI/navigation

## 1. Goal

Add **model/persistence-only scaffolding** for nested canvases/portals so later slices (navigation, rendering, proxies/mutability enforcement) have stable contracts.

This slice delivers explicit core contracts and a round-tripped shell persistence shape. It delivers **no new UI, no navigation, no renderer changes, and no filesystem behavior changes**.

## 2. Scope & decisions

- **Chosen outcome:** (1) Model/persistence only — no new visible navigation/UI behavior.
- **Chosen layering:** **(C) Both, end-to-end** — `workspace_core` contracts **and** round-tripped through `workspace_shell_dpg` scene/persistence, but still no UI/navigation.
- **Chosen approach:** **B — Explicit typed sections + `CanvasDocument` envelope** (v3 sidecar), preserving current card/object rendering path.

### In scope (minimum concept set, scaffolded now)

- **Canvas document/source identity:** a `CanvasDocument` (or equivalent) record for the canvas being represented (identity + source ref, e.g. folder/file-backed), so placements/portals have a home.
- **Portal/projection placement:** a record on a canvas referencing a **target canvas/source**, carrying its own placement/view/projection state and a **mode hint** (`enter` vs `open-in-place`) as metadata only.
- **Proxy/reference placeholder:** an explicit record/type **distinct from local objects**, holding source/target identity refs — representable, not resolved/mirrored.
- **Mutability/gate placeholders:** fields/defaults recorded (e.g. read-only-linked by default) but **no enforcement** and no gate UI.
- **Nesting:** representable via target refs; **no cycle detection/guards** logic (beyond being structurally representable).

### Out of scope (deferred)

- Portal frame rendering, enter/open-in-place navigation, breadcrumbs.
- Proxy data resolution/mirroring.
- Mutability enforcement, gate UI, copy-on-write/explicit-gate flows.
- Cycle detection/guards.
- Any new `Dispatcher` commands or menu actions for portals.
- Any filesystem behavior changes.

## 3. Architecture (Approach B)

Explicit core contracts aligned to redesign `step-04` plus a versioned shell-persistence envelope that round-trips them. The existing card/object rendering path remains the only thing drawn.

### 3.1 `workspace_core` (pure, DPG-free) — explicit contracts

- **Canvas document/source identity:** `CanvasDocument` (or equivalent) with stable canvas identity + **source ref** (e.g. folder/file-backed context) + optional label/title + extension/metadata namespace. Represents “the canvas being described” (current folder-backed canvas = source/home case).
- **Portal/projection placement:** first-class record on a canvas referencing a **target canvas/source**, with its own `placement_id`, local placement/view rect (`x,y,w,h` and/or view/projection placeholders), local `view_state`/projection placeholder, **mode hint** (`"enter" | "open_in_place"`) as metadata only, `mutability` placeholder, and `extensions`.
- **Proxy/reference placement:** explicit placeholder record/type **distinct from local objects and from portals**, holding `placement_id`, target/source identity refs (building on/clarifying `ProxyPlacement`/`SourceRef`), optional label/kind/local placement placeholders, `mutability` placeholder, and `extensions` — representable, **not resolved/mirrored**.
- **Mutability/gate placeholders:** fields/defaults recorded on relevant records (e.g. `access: "read_only_linked"` default) with **no enforcement**.
- **Nesting:** representable via target refs; **no cycle detection/guards** logic.

### 3.2 `workspace_shell_dpg` persistence/scene mapping (round-trip, no render)

- **v3 sidecar envelope** (`.canvas/shell_canvas.json`, `SUPPORTED_VERSIONS` includes 1, 2, 3):
  - Top-level: `version`, `canvas` (document info), `cards` (existing durable card/object records, unchanged shape/meaning), `portals` (portal records), `proxies` (proxy/reference records).
  - Typed/discriminated sections keep portals/proxies explicit and distinct from `cards`.
- **Load:** v1/v2 normalize into the v3 in-memory shape (synthesize minimal `canvas` for current folder-backed canvas, empty `portals`/`proxies`) while preserving existing card behavior. v3 parses all known sections; missing `portals`/`proxies` treated as empty. Unknown-but-well-formed content handled conservatively so scaffolding data is not dropped.
- **Save:** always emit **v3** with `canvas` + `cards` + `portals` + `proxies`; **non-lossy** round-trip for known sections. `cards` remain durable-only; ephemeral helpers never saved/resurrected.
- **Renderer/scene draw path:** operates on the existing card/object set only — portal/proxy records stored/mapped but **not rendered, not selectable, not actionable**.

## 4. Data shapes & fields (proposed)

Principles: explicit, minimal, serializable placeholders; align with existing ids (`CanvasId`, `ElementId`, `PlacementId`, `SourceRef`); no behavior/enforcement. Exact field names/types may be refined in implementation if meaning holds.

### 4.1 Core contracts

- **`CanvasDocument`**
  - `canvas_id`: stable canvas identity (`CanvasId`/string).
  - `source`: source/home ref for this canvas (folder/file-backed context; reuse/extend `SourceRef` or a source descriptor).
  - `title`/`label` (optional placeholder), `extensions` (dict/namespace).
- **Portal/projection placement**
  - `placement_id` (`PlacementId`/str).
  - Local placement/view rect: `x, y, w, h` (and/or view offset/zoom placeholders) so it can be positioned later.
  - `target`: reference to target canvas/source.
  - `mode`: hint `"enter" | "open_in_place"` (metadata only).
  - `view_state`/projection placeholder (dict).
  - `mutability`: placeholder (e.g. `access: "read_only_linked"` default), unenforced.
  - `extensions` (dict).
- **Proxy/reference placement**
  - `placement_id`.
  - `target`: `SourceRef`/element+canvas ref or source descriptor — **not** the source itself.
  - `label`/kind hint (optional), optional local placement placeholders (`x,y,w,h`).
  - `mutability` placeholder, `extensions`.
  - Distinct type/record from local cards and from portals.

### 4.2 Shell persistence v3 envelope

- **Top-level:** `{"version": 3, "canvas": {…}, "cards": [ …existing durable card records… ], "portals": [ … ], "proxies": [ … ]}`
- **`cards`:** preserved for today’s durable objects/virtual notes; renderer draws this set only.
- **`portals` / `proxies`:** typed arrays of plain-JSON records with fields above; empty/missing treated as none; round-tripped without loss in v3.
- **`canvas`:** always written in v3 (for current folder-backed canvas, derived from folder/source context); v1/v2 loads synthesize a minimal `canvas` block.
- **Compat:** `SUPPORTED_VERSIONS = (1, 2, 3)`; v1/v2 behavior for existing cards remains identical.

## 5. Round-trip & compatibility rules

- **Read (v1/v2):** load `cards` as today; normalize to v3 in-memory shape with synthesized minimal `canvas` (from opened folder context) and `portals=[]`, `proxies=[]`. Existing durable card/virtual-note behavior identical.
- **Read (v3):** parse `canvas`, `cards`, `portals`, `proxies`; missing `portals`/`proxies` → empty. Round-trip known fields; conservative handling for unknown-but-well-formed content.
- **Write:** always emit v3 with `canvas` + `cards` + `portals` + `proxies`; non-lossy for these sections. `cards` serialization keeps meaning (durable-only, no ephemeral resurrection).
- **Renderer/behavior:** existing card/object path only; portals/proxies not rendered, not selectable, not actionable; **no new `Dispatcher` commands**.

## 6. Invariants & boundaries

- **Distinctness:** portal and proxy/reference records are explicit and distinct from local object cards and from each other.
- **Placeholders, not enforcement:** `mode` and `mutability` are metadata/defaults only — no resolution/mirroring, no gate enforcement, no cycle detection/guards, no navigation.
- **Purity/boundaries:** new/changed core types and pure helpers remain **DPG-free**; filesystem remains read-only; no `node_editor` APIs.
- **No behavior change:** current rendering, selection/drag/resize, representations, folder listing, and existing persistence semantics for cards remain unchanged.

## 7. Verification / tests

Meaningful tests; `./tasks.sh test` must be green before commit.

- **Persistence (`workspace_shell_dpg`):**
  - v3 save/load round-trips `canvas`, `cards`, `portals`, `proxies` without loss (including placeholder fields: mode/mutability/target refs/view/placement).
  - v1 and v2 loads normalize correctly (existing card data intact, `portals`/`proxies` empty, `canvas` synthesized).
  - Ephemeral never saved/resurrected; durable card behavior unchanged.
- **Core (`workspace_core`):**
  - Construction/shape of new contracts (`CanvasDocument`, portal/projection, proxy/reference records, mutability/mode placeholders) as applicable.
  - Core modules remain UI-free (DPG-free).
- **Regression:** existing scene/folder/persistence/representation/adapter-related unit tests remain green.
- **Coupling checks:** no `dearpygui` in `workspace_core` or pure shell modules touched; no `node_editor` in `workspace_shell_dpg`.
- **Explicit non-tests:** no UI smoke for portals/proxies (none rendered), no dispatcher/command tests for portal actions (none added).

## 8. Alignment with redesign docs

- **`step-04`:** introduces `CanvasDocument` vs view/projection separation, portal/projection and proxy/reference concepts, mode (enter vs open-in-place) and mutability as explicit metadata/placeholders — without implementing navigation, overlay rendering, or gates.
- **`step-01`:** preserves identity/ref distinctions (source vs placement/proxy identity) via explicit records and refs.
- **`step-07` Slice D/C:** provides data/persistence scaffolding to unblock later portal navigation and proxy/reference behavior slices.

## 9. Risks / notes

- **Schema evolution:** v3 envelope and field names are scaffolding; later slices may extend them (additive fields preferred). Keep load tolerant per rules above.
- **Mapping clarity:** even if not rendered, portal/proxy records must remain clearly distinct from `cards` to avoid conflation when UI work begins.
- **Scope creep:** resist adding rendering, commands, or enforcement in this slice. 
