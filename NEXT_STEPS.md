# NEXT_STEPS.md — Active Queue

Only the immediate work. Completed items move to `PROJECT_STATE.md`.

## Completed — Tab Architecture & API Fix (2026-11-04 to 2026-11-05)

- ✅ Tab bar positioned below toolbar
- ✅ Root tab (non-closable) always present
- ✅ Open boxes create new tabs with their own canvas state
- ✅ Tab switching works
- ✅ Tab closing saves state and switches to another tab
- ✅ All canvas handlers updated to use active tab state
- ✅ Tab close callback API fix: removed non-existent `set_tab_close_callback()` API call; tab closing now handled natively via dearpygui's `closable` flag

## Completed — Merge & Review (2026-11-06)

- ✅ `m2-editor-polish` fast-forwarded into `main` (`c478ef8`); branch deleted locally
- ✅ 83 tests green on `main`; headless startup exits 0
- ✅ Step-by-step review written: `CODE_REVIEW_2026-11-06.md`

## Now — Review Follow-ups

1. ✅ **P0: fix duplicate-tab reopen** — `_open_box_tab` switches to an existing `tab-<box_id>`; verified by `test_reopening_existing_box_tab_switches_without_duplicate` and mutation.
2. ✅ **Tab-close lifecycle** — `_close_tab()` plus `_reconcile_tabs(owner_canvas, box_id)` close the tab's box; verified by `test_close_tab_helper_returns_to_root_and_closes_box` and mutation.
3. ✅ **Tabs show child canvases** — each folder box tab renders its own `child_canvas` via `_render_canvas(canvas, include_children=False)`; `visible(include_children=False)` added to `canvas.py`.
4. ~~**Decide container architecture** — tabs vs inline expansion~~ — **tabs done; inline deferred pending a brainstorm.**
5. ~~**Fix Add Box inside a child box**~~ — removed the broken child-canvas offset loop; `_on_add_box` now groups on the active tab's canvas only. Full inline grouping is part of the deferred inline version.
6. **CLI parsing** — consume `--frames N` with its value; reject a missing/non-folder path.
7. **Test hygiene** — move or delete `editor/tests/test_editor_smoke.py`; replace the placeholder and tautological tests.
8. **M3** — wire `apply(op)` into canvas writes, or mark it explicitly unstarted.
9. **Docs** — refresh `MANUAL_TESTS.md` for tabs; decide on root scratch files; add a README.

## Later

- Group boxes as containers (M2 container feature).
- Zoom / infinite pane (I6), property inspector (I4).
- Inline containers: render `_render_canvas(child_canvas, container_parent, state, offset=box_pos)` inside a box node, flip `INLINE_CONTAINERS = True`, re-enable container clamping on resize/drag. **Requires a brainstorm before starting.**

## Superpowers Optimization (Analysis Complete 2026-11-04)

- [x] Analysis document: `docs/superpowers-analysis.md`
- [x] User approval received for AGENTS.md modifications
- [x] Phase 2: Remove duplication (global-rules, git discipline, answers section)
- [x] Phase 3: Add superpowers core (skills invocation, priority, red flags)
- [x] Phase 4: Add platform references
- [x] Phase 5: Test and verify token reduction — 79 tests passed

## Blocked

- Container architecture decision (tabs vs inline) blocks the tab lifecycle fixes and the group-box work.
