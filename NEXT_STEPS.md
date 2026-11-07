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

## Completed — Group-element Task 1/2 + Review Fixes (2026-11-07)

- ✅ Second review executed on the tab-first commit plus uncommitted group work; verdict "with fixes" (report archived in `~/.config/opencode/answers.md`)
- ✅ Working tree split into per-task commits: `cfe8844` (canvas helpers), `f4b0fda` (guarded actions), `f6a744a` (window fix), `a66dd37` (docs)
- ✅ All eight Important review findings fixed TDD-style; 100 tests green; every commit snapshot verified isolated
- ✅ Plan deviations ratified in the plan doc (take_out / close_container signatures, directional bridge format)
- ✅ Task 3 review expectations recorded in the plan: dragged frame must carry members; clamping; `open_container` rejecting groups

## Now — Task 4 (context menus), one decision first

0. **User decision needed: drag-out semantics.** The executor clamped member
   drags to the group rect (a clamp a drag can defeat is not a clamp), but the
   approved spec also says "dragging out ... clears data.group_id". And no
   single-member exit exists: `take_out` requires a real container, so it
   cannot exit a group. Choose: (a) keep clamp-only and add an explicit
   `leave_group` action + context menu item, or (b) make an escape drag clear
   membership, or (c) keep the clamp and only ever dissolve whole groups.
1. **Context menus** (plan Task 4): element menu = Open in tab / Open container /
   Close / Take Out / Put; canvas menu = Add Note; group menu may need the
   exit action from the decision above.
2. Hide/show semantics for groups (close hides members) land with the context
   menu work (declined-item ruling).
3. **CLI parsing** — consume `--frames N` with its value; reject a missing/non-folder path.
4. **Test hygiene** — move or delete `editor/tests/test_editor_smoke.py`; replace the placeholder and tautological tests.
5. **M3** — wire `apply(op)` into canvas writes, or mark it explicitly unstarted.
6. **Docs** — refresh `MANUAL_TESTS.md` for tabs; decide on root scratch files; add a README.

## Later

- Group-box element cross-container relations via virtual nodes (plan Task 6).
- Container views: `child_window` + `node_editor` (plan Task 5).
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

- Nothing. The group-element design was approved 2026-11-07; Tasks 3–6 proceed per the plan.
