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

1. **P0: fix duplicate-tab reopen** — switch to an existing `tab-<box_id>` instead of creating it; close the tab when its box closes.
2. **Decide container architecture** — tabs vs inline expansion (every tab currently shows the root canvas).
3. **Fix Add Box inside a child box** — subtract the container box's absolute origin; add a test.
4. **CLI parsing** — consume `--frames N` with its value; reject a missing/non-folder path.
5. **Test hygiene** — move or delete `editor/tests/test_editor_smoke.py`; replace the placeholder and tautological tests.
6. **M3** — wire `apply(op)` into canvas writes, or mark it explicitly unstarted.
7. **Docs** — refresh `MANUAL_TESTS.md` for tabs; decide on root scratch files; add a README.

## Later

- Group boxes as containers (M2 container feature).
- Zoom / infinite pane (I6), property inspector (I4).

## Superpowers Optimization (Analysis Complete 2026-11-04)

- [x] Analysis document: `docs/superpowers-analysis.md`
- [x] User approval received for AGENTS.md modifications
- [x] Phase 2: Remove duplication (global-rules, git discipline, answers section)
- [x] Phase 3: Add superpowers core (skills invocation, priority, red flags)
- [x] Phase 4: Add platform references
- [x] Phase 5: Test and verify token reduction — 79 tests passed

## Blocked

- Container architecture decision (tabs vs inline) blocks the tab lifecycle fixes and the group-box work.
