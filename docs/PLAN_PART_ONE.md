# Part One — Implementation Plan

**Goal:** finish the foundation: slices A–D of `design/foundation/step-07-feature-slices.md`.

**Architecture:** logic lives in modules that never import DearPyGUI. A `CanvasSession` owns the open folder, its scene, history and saving. A display list (`drawing.py`) says what to draw, and a thin painter draws it.

**Tech stack:** Python 3.13, DearPyGUI 2.3.1, Pillow, pytest, Xvfb + xdotool for the window tests.

**Spec:** `PROJECT.md`, `design/foundation/`.

## What was found on 2026-12-25

Built and working: canvas, move, resize, six representations, notes, portals (target, enter, look inside).

Missing from the foundation's own checklist:

- History records commands, but **there is no undo**. Nothing can be deleted.
- **The window had never been tested.** Every slice log says "manual smoke not run".
- A folder card cannot be entered without building a portal first.
- A damaged save file stops the program. A file that disappears loses its place for good. Moving between folders writes files even when nothing changed.
- No links, no read-only rules, no real copies, no loop guard, no groups.

## Decisions made while building

| Question | Decision | Why |
|---|---|---|
| Where does part one end? | Slices A–D. Named relations (E) and file operations (F) are part two. | The overview lists both as non-goals of the foundation. |
| How does undo work? | Each command stores the cards it changed, before and after. | One mechanism covers every command, also future ones. |
| Is history saved? | No, it lasts for the session. | Step 6.4 allows it; the final state is always saved. |
| Can a file card be deleted? | No. It can be hidden, and hidden cards can be shown again. | The file still exists. Deleting files is step 9. |
| What does a real copy of a file make? | A text file becomes a note. Pictures and folders are refused, with a reason. | Making files is step 9. |
| Can a linked file be edited? | No, only linked notes, after "Allow editing". | Same. |
| Text and zoom | Text grows and shrinks with the canvas. | "Does not lose its shape." |
| What can be linked? | Notes, files and folders. Portals and groups are refused, with a reason. | A portal can simply be made again; a linked group needs rules nobody has written yet. |
| What if the original changed before an undo? | The undo is refused and the newer words stay. | Never write over words the user has not seen. |

## Constraints

- No `dearpygui` import outside `adapter_dpg.py`, `painter_dpg.py`, `dialogs_dpg.py`. No `node_editor` anywhere.
- Nothing is written outside `.canvas/`.
- Every function and every non-obvious step has a short plain-English comment.
- A test must be able to fail. One logical change per commit.

## Review focus

1. A canvas someone else edited, or a save that is cut in half: open, say so, keep the broken file.
2. A folder that cannot be written: keep working, say it was not saved.
3. Clicking a button that floats above a card: the card must not react.
4. Typing in a dialog: Delete and Ctrl+Z belong to the text, not the canvas.
5. Portals that look at each other: stop and say so.

## Chunks

- [x] **0. Tidy.** Archive the first attempt, new layout, documents.
- [x] **1. See the window.** `tests/gui/harness.py`; tests that drag, edit, enter and look inside with a real mouse.
- [x] **2. Split the big file.** `scene_state.py`, `session.py`, `drawing.py`, `painter_dpg.py`, `dialogs_dpg.py` out of `adapter_dpg.py`.
- [x] **3. Undo, redo, delete, hide.** `Dispatcher.undo()/redo()`, commands `remove_placements`, `set_hidden`.
- [x] **4. Safe saving.** Damaged file kept aside, missing files parked, renames followed, unknown fields kept, no write without a change, short autosave delay.
- [x] **5. Drawing.** Text scales, wraps and stays in its card; accents and Polish letters work; projections use the same drawing.
- [x] **6. Moving around.** Double-click a folder or a portal to enter; open a folder as a portal; nested portals with a loop guard; reload; fit.
- [x] **7. Links.** Right-click inside a portal → use it here. Broken links stay and are marked.
- [x] **8. Permission and real copies.** `set_mutability`, `set_note_text` through a link, `make_real_copy`.
- [x] **9. Groups.** Ctrl-click several, group, fold, ungroup, rename.
- [x] **10. Finish.** `USING_IT.md`, a picture tour, the project opened inside itself, state files.
