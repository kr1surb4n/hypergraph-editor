# Step 1A — Virtual notes add/edit/view-full + resize/reflow (drawlist shell)

**Date:** 2026-11-11  
**Branch:** `secondary-main`  
**Spec:** `docs/superpowers/specs/2026-11-11-plan-3-notes-edit-resize-design.md` (approved)  
**Plan:** `docs/superpowers/plans/2026-11-11-plan-3-notes-edit-resize.md`

## Summary

Implemented Step 1A on top of the filesystem-cards drawlist shell: durable virtual notes can be added from right-click empty canvas, edited in an in-app DPG multiline popup (Save dispatches `set_note_text`), viewed as wrapped/clipped text on the card (Pillow-based layout), and resized via a bottom-right handle with live reflow (min 120×80). Committed view-local mutations flow through `workspace_core.Dispatcher`/`SceneState` and persist atomically to `.canvas/shell_canvas.json`; transient previews remain outside commands. Pure modules kept DPG-free; no `node_editor` APIs.

## Commits (slice)

- `ef900de` docs: add Step 1A notes add/edit/resize design
- `f69d3fe` docs: add Step 1A notes edit/resize implementation plan
- `c600a06` feat(shell): add Pillow text layout helpers for note wrapping
- `9a1d1d8` feat(shell): add scene resize preview state
- `375fc3f` feat(shell): add resize handle hit-testing
- `558756d` fix(shell): make resize handle hits respect card occlusion
- `9607cbb` feat(shell): add resize gesture command
- `3962e52` feat(shell): apply add-note, text, and resize commands in scene state
- `045247f` feat(shell): add canvas and note edit menu actions
- `3d62aa8` feat(shell): add note add/edit popup, wrapped rendering, and resize interaction

## Verification

- `./tasks.sh test` → **284 passed** (full suite), output clean.
- Coupling checks: no `import dearpygui`/`from dearpygui` in `workspace_core` or pure `workspace_shell_dpg` modules (`text_layout`, `scene`, `gestures`, `hittest`, `menu`, `persistence`, `folder_scene`, `representation_defaults`); no `node_editor` in `workspace_shell_dpg`.
- Manual DPG UI smoke: **not run** in this environment (requires display). README smoke checklist updated.

## Files / behavior

- Pillow dependency + `text_layout.py` (deterministic font fallback, wrap/layout).
- Scene resize preview/effective size; occlusion-aware resize handle hittest; `ResizeGesture` (min clamp, preview isolation).
- `SceneState` command handling: `add_note`, `set_note_text`, `resize_placement` (defensive validation, min 120×80).
- Menu: canvas “Add note”, card “Edit note” intent; adapter integrates render (wrapped/clipped notes), handle-first input, resize/drag commit+persist, add/edit popup flow.
- Persistence: note add/edit/resize durable round-trip covered by unit test.

## Notes

- Subagent dispatch for Task 7 was blocked by provider/model limits; Task 7 implemented inline with targeted/full tests and recorded ruling in SDD ledger.
- Untracked runtime artifact `hypergraph-easy-library/src/.canvas/` left uncommitted.
- Next: read-only text preview representation for files (see `NEXT_STEPS.md`).
