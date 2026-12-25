# Canvas-only Saved Helper Styling — Short Design

**Date:** 2026-11-13  
**Branch:** `secondary-main`  
**Status:** Proposed (awaiting approval) — UI styling only

## Intent / why

Make **canvas-only saved helpers** (objects not in the opened folder, persisted in `.canvas/` as user descriptions) visually clearer by giving **virtual notes** and **portal placeholders** distinct styling so they are easy to tell apart from each other and from folder-backed cards at a glance.

## Goals

- Give **virtual notes** a distinct helper style (different from folder-backed cards).
- Give **portal placeholders** a distinct helper style (different from folder-backed cards and from virtual notes).
- Keep behavior, persistence, commands, and card content/rendering logic unchanged except visual styling.
- Keep selection clearly visible (consistent selected-border highlight treatment).

## Non-goals / out of scope

- No new “canvas-only/saved” badges, labels, or text (styling only).
- No changes to how helpers are created, edited, moved, resized, persisted, or inspected (beyond unchanged behavior).
- No creation of ephemeral (non-persisted) helper objects.
- No changes to folder-backed card styling or to representation content rendering (image/preview/properties/note text/portal hints) other than card frame/fill/border styling where applicable.
- No `node_editor` APIs; no DPG use in pure modules.

## Constraints

- DPG drawlist styling lives in the adapter edge (`hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py`); pure modules remain unchanged/DPG-free.
- Filesystem remains read-only for this slice; no `.canvas` format or persistence changes.

## Current state

- Folder-backed/regular cards: neutral fill/border (e.g. unselected fill `(55,60,70,230)`, border `(180,180,190,255)`; selected fill `(70,120,180,220)`, border `(255,220,120,255)`).
- Portal placeholders: already distinct (purple/cyan frame) but included in this change per decision.
- Virtual notes: currently rendered with the same regular card frame styling as other cards.

## Approaches considered

- **A. Distinct “helper” pair, clear contrast (chosen).** Virtual notes get a warm/amber tint; portal placeholders get a cool teal/blue-green frame (changed from current). Strong at-a-glance separation among folder-backed / note / portal; selection highlight kept consistent. Low risk, purely visual.
- **B. Muted semantic pair (not chosen).** Softer green/olive notes and shifted violet portals; lower contrast, easier to miss.
- **C. Shared helper base with accents (not chosen).** Signals shared “helper” nature but harder to make clearly distinct with drawlist primitives.

**Decision:** Approach **A**.

## Design (how)

Update `render(...)` in `workspace_shell_dpg/adapter_dpg.py` to use dedicated frame colors per helper type:

- **Virtual notes** (canvas-only saved notes; e.g. `_is_note_card` with non-folder-backed/durable note context as currently identified for note rendering) — warm/amber style, distinct from folder-backed:
  - Unselected: warm fill and amber border (e.g. fill `(90,75,45,230)`, border `(210,170,90,255)`).
  - Selected: brighter warm fill, consistent selected highlight border (e.g. fill `(120,95,55,230)`, border `(255,220,120,255)`).
- **Portal placeholders** (`is_portal_card`) — cool teal/blue-green frame, distinct from notes and folder-backed (replaces current portal palette):
  - Unselected: teal fill and border (e.g. fill `(45,80,85,230)`, border `(100,210,200,255)`).
  - Selected: brighter teal fill, consistent selected highlight border (e.g. fill `(60,105,110,230)`, border `(255,220,120,255)`).
- **Folder-backed/regular cards:** unchanged neutral styling.

Exact RGBA values may be tuned slightly during implementation for readability/contrast while preserving the warm-note vs cool-teal-portal distinction and consistent selection highlight.

## Verification

- `./tasks.sh test` remains green (no behavior/model/persistence changes expected).
- Manual DPG UI smoke (environment permitting): confirm notes and portals show distinct styles from each other and from folder-backed cards, with selection still clear.

## What’s left to the builder

- Apply the styling split in the adapter render path (including ensuring virtual notes use the note helper style rather than the regular card style where appropriate).
- Minor RGBA tuning if needed for contrast; keep tests/coupling checks green.
- Update docs/state only if needed for accuracy (optional).
