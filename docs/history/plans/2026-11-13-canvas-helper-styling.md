# Canvas-only Saved Helper Styling Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give canvas-only saved helpers distinct DPG drawlist styling so virtual notes and portal placeholders are visually distinguishable from each other and from folder-backed cards.

**Architecture:** UI-only change in `workspace_shell_dpg/adapter_dpg.py` `render(...)`: assign dedicated frame fill/border colors to portal placeholders (teal/blue-green, replacing current palette) and to canvas-only virtual note cards (warm/amber), while keeping folder-backed/regular cards unchanged and selection highlight consistent. No model, persistence, command, or pure-module changes.

**Tech Stack:** Python 3.13, Dear PyGui drawlist (adapter edge), existing `workspace_shell_dpg` rendering helpers (`is_portal_card`, `_is_note_card`), pytest via `./tasks.sh test`.

**Spec:** `docs/superpowers/specs/2026-11-13-canvas-helper-styling-design.md`

## Global Constraints

- UI styling only: no behavior, persistence, command, content, or menu changes; no creation of ephemeral (non-persisted) helper objects.
- DPG/dearpygui usage only at the adapter edge (`adapter_dpg.py`); pure modules remain unchanged and DPG-free. No `node_editor` APIs in `workspace_shell_dpg`.
- Folder-backed/regular card styling unchanged; virtual notes and portal placeholders must differ from each other and from folder-backed cards.
- Keep selection clearly visible with consistent selected-border highlight treatment (e.g. selected border `(255,220,120,255)`).
- Exact RGBA values may be tuned slightly for readability/contrast while preserving warm-note vs cool-teal-portal distinction (spec values are the intended defaults).
- Style: plain-English comments above every function and above non-obvious logical steps when modified; keep accurate. Conventional commits.
- Project workflow: when the slice is completed, update `PROJECT_STATE.md`/`NEXT_STEPS.md` and add a work log as appropriate, and run `./tasks.sh test` before finishing.

## Review Focus

1. **Helper type targeting:** virtual notes (canvas-only saved notes) get the warm/amber helper style and folder-backed/non-helper cards do not; portal placeholders get the teal helper style. Styling must not be applied to folder-backed cards.
2. **Distinct palettes:** virtual note style, portal style, and folder-backed/regular style are all visually distinct from each other (unselected and selected states).
3. **Selection visibility preserved:** selected state remains clearly visible (consistent highlight border) for notes, portals, and regular cards.
4. **No behavior/persistence regressions:** only frame fill/border styling changes in render; content branches (image/preview/properties/note text/portal hints), hit-test/gestures/commands/persistence unchanged. `./tasks.sh test` remains green.
5. **Boundaries:** no `dearpygui` added to pure modules; no `node_editor` in `workspace_shell_dpg`; no filesystem/`.canvas` format changes.

## File Structure

- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py` — apply dedicated fill/border colors in `render(...)` for virtual note helper cards and portal placeholder cards; keep regular card styling unchanged.
- Modify (if recording completion): `PROJECT_STATE.md`, `NEXT_STEPS.md`
- Create (if recording completion): `work_logs/YYYY-MM-DD_HH-MM_canvas-helper-styling.md`
- Modify (optional, only if needed): `hypergraph-easy-library/src/workspace_shell_dpg/README.md` — not expected for styling-only.

---

### Task 1: Apply distinct styling for virtual notes and portal placeholders

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py`

**Interfaces:**
- Consumes: existing `SceneCard` fields/flags, `is_portal_card(card)`, `_is_note_card(card)` (or equivalent canvas-only note identification consistent with current render/note behavior), `render(...)` drawlist parameters.
- Produces: updated `render(...)` that draws (1) portal placeholder frames with teal/blue-green style, (2) virtual note cards with warm/amber frame style, (3) other/folder-backed cards with unchanged neutral style; selection highlight consistent.

**Intended palette (Approach A, tunable slightly):**
- Virtual notes: unselected fill `(90,75,45,230)`, border `(210,170,90,255)`; selected fill `(120,95,55,230)`, border `(255,220,120,255)`.
- Portal placeholders: unselected fill `(45,80,85,230)`, border `(100,210,200,255)`; selected fill `(60,105,110,230)`, border `(255,220,120,255)`.
- Folder-backed/regular (unchanged): unselected fill `(55,60,70,230)`, border `(180,180,190,255)`; selected fill `(70,120,180,220)`, border `(255,220,120,255)`.

- [ ] **Step 1: Locate and plan the render styling branches**

Read `render(...)` in `adapter_dpg.py` (portal branch draws its own rectangle/colors; non-portal path computes regular `fill`/`border` then draws rectangle before content branches). Identify where to (a) change portal colors to teal/blue-green and (b) detect canvas-only virtual note helper cards in the non-portal path to apply warm/amber colors instead of regular. Ensure folder-backed cards keep regular colors.

- [ ] **Step 2: Implement styling changes**

- Update portal placeholder frame colors to teal/blue-green (unselected/selected as above, keeping selected border consistent).
- For non-portal cards, when the card is a canvas-only virtual note helper (e.g. `_is_note_card(card)` and not a folder-backed card — consistent with “canvas-only saved helper”), set warm/amber fill/border (unselected/selected); otherwise keep existing regular colors.
- Draw the card rectangle with the chosen fill/border as today. Keep all content rendering branches (image/preview/properties/note text/default/portal hints) and behavior unchanged.
- Add/update a brief plain-English comment above the non-obvious styling choice if helpful; keep existing function comments accurate.

- [ ] **Step 3: Run tests and coupling checks**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && ./tasks.sh test`  
Expected: PASS (all tests green; styling-only).

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && rg -n "node_editor" hypergraph-easy-library/src/workspace_shell_dpg`  
Expected: no matches.

- [ ] **Step 4: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py
git commit -m "feat(shell): style canvas-only helper cards"
```

(Manual DPG UI smoke recommended when a display is available: notes warm/amber, portals teal/blue-green, folder-backed unchanged, selection clear.)

---

### Task 2: Record completion (state, queue, work log)

**Files:**
- Modify: `PROJECT_STATE.md`, `NEXT_STEPS.md`
- Create: `work_logs/YYYY-MM-DD_HH-MM_canvas-helper-styling.md`
- Modify (only if needed): `hypergraph-easy-library/src/workspace_shell_dpg/README.md`

- [ ] **Step 1: Update state and queue docs**

- `PROJECT_STATE.md`: record completion of canvas-only saved helper styling on `secondary-main` (virtual notes warm/amber, portal placeholders teal/blue-green, folder-backed unchanged; UI-only, no behavior/persistence change), note commit/HEAD and test count, manual DPG smoke status.
- `NEXT_STEPS.md`: mark **#1 Ephemeral helper UX — clearer non-persisted helpers in UI** done (clarified as canvas-only saved helpers: virtual notes + portal placeholders styled distinctly) and renumber/keep remaining queue (#1/#2 as applicable: e.g. further canvas/portal UI/behavior follow-ups). Keep deferred items consistent (#3 open portal destination, #4 local `.canvas` images, targeted `editor/` & `hypergraph_easy/*` vs current comparison).

- [ ] **Step 2: Add work log**

Create `work_logs/YYYY-MM-DD_HH-MM_canvas-helper-styling.md` (current time) summarizing: clarified meaning (canvas-only saved helpers = virtual notes + portal placeholders, not folder files, persisted in `.canvas/`), approach A, palette choices, files changed, verification (`./tasks.sh test`), and manual smoke status/out-of-scope.

- [ ] **Step 3: Commit**

```bash
git add PROJECT_STATE.md NEXT_STEPS.md work_logs/*canvas-helper-styling*.md hypergraph-easy-library/src/workspace_shell_dpg/README.md
git commit -m "docs: record canvas helper styling slice"
```

(Include README only if modified. Do not commit `.superpowers/` or `hypergraph-easy-library/src/.canvas/`.)

## Execution Handoff

After saving and self-reviewing the plan, ask the user to review and choose an execution method (**Subagent-driven** or **Native**) before implementation, unless an execution method has already been supplied.
