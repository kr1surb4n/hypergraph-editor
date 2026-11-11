# Plan 3 (Step 1A) — Virtual Notes: Add, Edit, View Full, Resize/Reflow (Design)

**Date:** 2026-11-11  
**Status:** Draft for approval  
**Branch:** `secondary-main` (`main` left clean until redesign work is merged)  
**Builds on:** Plan 3 foundation and filesystem-cards slice (`workspace_core` commands/dispatcher/history, `workspace_shell_dpg` scene/render/menu/persistence/adapter, durable virtual notes in `.canvas/shell_canvas.json`)  
**Replaces in queue:** original Step 1 “text preview representation (read-only) for file contents” is deferred in favor of this notes-first slice (see Non-goals/Follow-on).

## Intent and why

Make virtual notes a usable, first-class canvas object in the drawlist shell: create a note, write and edit its text, read it in full on the canvas (within the card), and resize the card so text reflows. This builds the core interaction primitives (content create/edit, render-by-size, resize as committed view state) that later representations (including read-only file text/image previews) can reuse, while keeping filesystem data read-only.

## Goals

- **Add note:** right-click on empty canvas → “Add note” creates a **durable virtual note** card at the click position with placeholder text (e.g. `New note`) and immediately opens the edit popup.
- **Edit:** edit note text in an **in-app DearPyGui multiline popup** (`add_input_text(multiline=True)`); saving updates the note’s `note_text` via a dispatched command and persists as a durable virtual note.
- **View in full (on canvas):** for the virtual-note representation, render the note’s text **wrapped to the card width** and **clipped at the bottom** when it overflows (no auto-grow). Resizing reveals more/less text (reflow).
- **Resize/reflow:** drag a **bottom-right corner handle** to resize the card; enforce a minimum size of **120×80 px**. Resizing is a committed, reversible view-local change (position/size persisted like other view state) and causes text to reflow to the new width.
- **Accurate wrapping:** use **Pillow** to measure/wrap text to pixel width (given a defined font/size) so line breaks are accurate for reflow; rendering remains in the DPG drawlist (`draw_text` per line/run).
- **Command/dispatcher boundary:** all committed mutations of scene/view state (add note, set note text, resize, and existing move/set-representation) go through `workspace_core.Dispatcher`/commands; only transient interaction previews are outside commands.
- **Persistence:** durable virtual notes continue to save/load in `.canvas/shell_canvas.json` (placement, size, label/kind, representation, `note_text`); ephemeral objects remain never persisted.

## Non-goals

- No read-only **file content** text preview, no mime/extension/binary/hex detection, and no image display in this slice (deferred; filename-first/minimal processing remains default for file-backed cards).
- No filesystem mutations (no create/rename/move/copy/delete of real files, no writing file contents).
- No in-card inline text editing (editing is via popup), no syntax highlighting, and no rich/styled text rendering on the card in this slice (plain single-style text only).
- No auto-grow card height to fit text (overflow clips at bottom by design).
- No canvas/portal behavior, no named relations UI, no drag/drop file operations, no full `.canvas` migration.

## Anti-goals (what would make this a failure)

- Bypassing the `workspace_core.Dispatcher` for committed note/placement/view changes.
- Persisting ephemeral helpers or mutating the real filesystem.
- Losing or corrupting existing durable virtual notes or file-backed view state in the sidecar.
- Coupling pure modules to DearPyGUI or introducing `node_editor`/legacy editor behavior in `workspace_shell_dpg`.

## Constraints

- Work on `secondary-main`; do not merge into `main` until redesign work is ready.
- Follow project rules: plain-English comments above functions/logical steps, TDD for pure logic, atomic sidecar writes, no secrets/generated artifacts committed, conventional commits, run `./tasks.sh test` before finishing changes.
- `workspace_core` and pure `workspace_shell_dpg` logic remain free of `dearpygui` imports; the adapter is the DPG edge.
- Pillow is added as a dependency for text measurement/wrapping; font choice/loading must be explicit and work in the supported environment (builder to pin a sensible default font/size and document it).

## Approaches considered

1. **Drawlist-native + command-driven state + Pillow wrapping (chosen).** Render note text in the drawlist by computing wrapped lines with Pillow metrics (reflow per render/size), clip to card bounds. Edit in a DPG multiline popup. Add/edit/resize/move commit via dispatcher commands; gestures handle move and resize previews. *Tradeoff:* fits existing architecture, pure logic testable, no camera/overlay fights, accurate wrap with Pillow; requires explicit font handling and custom resize hit-testing.
2. **Overlay DPG widgets for note text/editing.** Use positioned widgets instead of drawlist text. *Tradeoff:* native widget behavior but hard to sync with camera pan/zoom in this drawlist-first shell; higher integration risk. Rejected.
3. **Drawlist-native with approximate/manual wrapping only.** No measurement library. *Tradeoff:* simpler deps but uneven wrap; user chose to include Pillow for accuracy. Rejected as sole approach (Pillow included per decision).

**Chosen:** Approach 1 + 3 element — drawlist-native, command-driven, with **Pillow** for accurate wrapping (user-approved).

## Design (decided)

### 1) Add note (right-click empty canvas)
- Right-click on **empty canvas** (no card hit) opens a canvas/background context action **“Add note”** (distinct from the existing card context menu).
- Action creates a **durable** `SceneCard` (`kind="note"`, `ephemeral=False`, `representation_id="virtual_note"`, `source_path=None`) at the click world position with default size large enough for the placeholder (>= 120×80, exact default a builder detail), `label`/identity as appropriate, and `note_text` set to placeholder **`New note`**.
- **Placement id (design call):** generate a unique `placement_id` for each new note (e.g. `note:<uuid4-hex>` or equivalent UUID-based form) that cannot collide with file-backed ids (`fs:...`) or existing cards; the id remains stable once created and is persisted/loaded with the note.
- Creation is committed via a dispatcher command (e.g. `add_note`) so it is recorded consistently with other view-local changes; the new note is selected and its **edit popup opens immediately**.
- The created note is persisted by the existing durable-save path.

### 2) Edit note (popup)
- Editing uses an in-app DPG window/popup containing a **multiline `add_input_text`** prefilled with the current `note_text`.
- **Save/confirm** commits a `set_note_text` (name/detail a builder choice consistent with command conventions) view-local command through the `Dispatcher` carrying `placement_id` and new text; on success the scene updates, redraws, and durable state persists. **Cancel/close without save** leaves `note_text` unchanged.
- The popup is the only edit surface in this slice (no in-card typing). It should allow viewing/editing the full text (multiline, scrollable as provided by the widget).

### 3) View on canvas (wrapped, clipped)
- When a card is shown with the **virtual note** representation (`view_kind="note"`, `content_hint="note_text"`), the adapter renders the card body as the note’s `note_text` (or placeholder when empty) **wrapped to the card’s inner text width** and **clipped to the card’s inner height** (bottom overflow hidden). No auto-grow.
- Wrapping/reflow uses **Pillow** text measurement against an explicit font/size to compute line breaks for the available width; lines are drawn with `draw_text` and clipped to the card rect. Exact font family/size, padding, and line spacing are builder details but must be consistent between measurement and drawing so reflow is accurate.
- Representation-aware rendering: `render()` must branch on representation/view intent (at least `virtual_note`/note vs path_name/label vs fallback) rather than drawing only `label` for every card; file-backed cards keep their current path/name/label display.

### 4) Resize and reflow
- **Resize scope (design call):** in this slice, resize is enabled for **all cards** in the drawlist shell (notes and file-backed cards alike) via the bottom-right handle, so view sizes are adjustable consistently; the implementation must keep an easy extension point to restrict resize by representation/type later.
- A resizable card exposes a **bottom-right corner resize handle** (hit zone, e.g. ~16×16 px in screen or world space as appropriate to hit-testing) with pointer cursor/affordance a builder detail. The bottom-right handle is the resize affordance in this slice.
- Dragging the handle starts a resize interaction that previews `w/h` changes (transient, like drag preview) and, on release with change, commits a **`resize_placement`** (or equivalent) view-local, reversible command via the `Dispatcher` with new/delta size; minimum enforced **120×80 px**.
- Resize triggers reflow on redraw (wrapped lines recomputed from new width/height). Move and resize remain distinct gestures; hit priority (corner vs body) must be unambiguous.

### 5) Commands and state (indicative)
- New/extended commands (exact names/payloads per project conventions): **add note** (create durable note at position with placeholder text/id/size as needed), **set note text** (`placement_id`, text), **resize placement** (`placement_id`, resulting `w`/`h` and/or deltas sufficient for the change). Existing `move_placement` and `set_representation` unchanged in meaning.
- **Apply/policy layer (answered by project pattern):** the drawlist shell dispatches through `Dispatcher` against its adapter `SceneState` (`workspace_shell_dpg/adapter_dpg.py`), which implements `can_write_shared_data` and `_apply_command`. New commands must be handled there (and in `Scene`/pure helpers as appropriate) so committed changes update the shell scene consistently; this follows the existing `move_placement`/`set_representation` pattern in the shell.
- **Reversibility/history (design call):** new commands are marked `reversible=True`, `scope=VIEW_LOCAL` and recorded in `History` consistent with existing commands. Implementing an actual `undo()` execution path is out of scope for this slice (the project currently records history but does not execute undo); payloads should carry clear before/after or delta information where natural, but full undo behavior is not required now.
- `Scene`/`SceneCard` gain only what’s needed (e.g. transient resize preview paralleling drag preview) while keeping committed bounds authoritative; `note_text`, `w`, `h`, `x`, `y`, `representation_id`, `ephemeral` semantics preserved.

### 6) Menu and interaction wiring
- **Empty-canvas context menu:** includes “Add note”.
- **Card context menu:** continues to offer “Represent as…” and “Inspect”; may add “Edit note” for virtual notes (builder detail) — not required if add/popup flow is sufficient, but edit must be reachable for an existing note.
- Inspect remains read-only and should reflect note text presence/summary as appropriate.

## Testing and verification

- **Pure/unit tests (TDD):** Pillow-based wrapping helper (given width/font/size returns expected line breaks/clipping behavior) independent of DPG; command/state behavior for add note, set note text, resize (min size enforced, reversible/view-local as specified); resize/move gesture logic and hit priority where pure; scene preview commit/clear for resize; persistence round-trip of durable notes including `note_text` and resized `w/h`; representation-aware render decisions where testable without a display; menu/model includes add-note (empty canvas) and edit affordance as decided.
- **Coupling checks:** no `dearpygui` in pure modules; no `node_editor` in `workspace_shell_dpg`. `Pillow` used only where appropriate (pure helper/adapter boundary as designed) without leaking DPG concerns.
- **Full suite:** `./tasks.sh test` reported green before completion. Manual smoke of the DPG shell is recommended but may be environment-limited; automated tests must cover the logic.

## What’s left to the builder

- Exact command names/payload schemas aligned with existing `Command`/dispatcher conventions (including how add/set-text/resize payloads encode the change) and concrete `SceneState._apply_command` handling in the shell.
- Default note size on creation, placeholder exact string if refined, and whether selecting/double-clicking a note opens the popup (in addition to open-on-create).
- Precise resize hit-zone size/shape, cursor/visual affordance, and interaction with selection/drag (corner wins over move when in handle).
- Pillow font source (bundled/path/system), font size, padding, and line-height values kept consistent between measurement and `draw_text`.
- How clipping is implemented in drawlist (scissor/clip rect or line cutoff) within DPG capabilities.
- Where to expose “Edit note” in UI (card context menu item and/or double-click) so existing notes are editable; and empty-canvas menu construction details.
- How to structure an easy future per-representation/type resize gate (resize is enabled for all cards in this slice per the design call above).

## Builder-check resolutions (design calls)

A builder check raised four questions; all are resolved below (no open “theirs” questions):

1. **Undo/inverse semantics:** commands are `VIEW_LOCAL`, `reversible=True`, and recorded in `History` (consistent with current project behavior). Actual undo execution is out of scope; payloads should capture change information clearly, but implementing `undo()` is not required.
2. **New note identity:** `placement_id` is generated as a unique, stable id (e.g. UUID-based, such as `note:<uuid4>`) that does not collide with `fs:` file-backed ids or existing cards, and is persisted.
3. **Apply/policy layer:** new mutations are applied in the shell adapter `SceneState`/scene (same pattern as `move_placement`/`set_representation`), dispatched via `workspace_core.Dispatcher`.
4. **Resize scope:** enabled for all cards in this slice via the bottom-right handle (min 120×80), with a clear extension point to restrict by representation/type later.

## Follow-on (next steps)

- **Step 1 (original, deferred):** read-only text preview representation for file contents (mime/extension detection, binary/hex/image representations), built on the render-by-size/reflow pipeline.
- Syntax highlighting and rich/styled text (tokenized/span drawing), and/or richer editor integrations.
- Per-representation resize/edit capabilities formalized in the representation contract/registry.
- File-explorer operations and other Step 3/4/6 redesign increments.