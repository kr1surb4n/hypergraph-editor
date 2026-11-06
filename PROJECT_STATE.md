# PROJECT_STATE.md — Hypergraph Workbench

High-level progress. Updated after every logical change.

## Phase

**Editor polish on `m2-editor-polish`.** `m2-canvas` is frozen for the user's manual Gherkin pass and fast-forwarded into `main` at `46c9108` (72 tests green). Active work continues on `m2-editor-polish`, branched from `main`: Add Box, box open/close, editable notes, keyboard shortcuts, toolbar. **USER REVIEW: Core features broken — toolbar missing, Add Box crashes, resize broken, note width not fixed, container approach needs rethink.** After basics work: wire `apply(op)` into canvas writes (M3).

## Progress

- [x] Handoff material read (`docs/colibri-chat.json`, `current-results.txt`, `my-last-question.md`)
- [x] Git repository created, initial commit
- [x] Requirements clarified with the user (round 2)
- [x] Working process written into `AGENTS.md`
- [x] Root-of-truth decided: **project document** (agreed 2026-10-30)
- [x] Library workflow picked: **A** (editor-first extraction) with C's habit — model written as if it were already the library
- [x] Canvas is an interface to the computer: a folder is an infinite canvas, files/folders are node types
- [x] Three layers agreed: **world** (disk, read-only) / **presentation** (position, shape, behaviour) / **graph** (relations, later hyperedges)
- [x] Design doc written and **approved** 2026-10-30
- [x] M1 implementation plan written (`docs/superpowers/plans/2026-10-30-m1-model.md`)
- [x] Phase 1 — Model (`hypergraph_easy`: model, listing, canvas, store, identity; 32 tests) **merged to main**
- [x] Phase 2 — Canvas (entry point, node editor, drag persistence, right-click note, toolbar box visible, double-click open/close via global handler, note text editable via add_input_text with bounded width, boxes resizable via DPG corner drag + resize handler persisting w/h; open boxes appear as containers with ▼ theme; all wired through `editor/actions.py`; P0 blockers I0-I3 fixed, I7 note width + box width done on `m2-editor-polish`)
- [ ] Container feature (M2) — Model: `Canvas.containers` tracking, relative coords on open/close, `_walk()` yields children at relative (0,0) offset
- [ ] Container feature (M2) — View Task 2: drag open box moves children together
- [ ] Container feature (M2) — View Task 3: clamp child drag to box bounds
- [ ] Container feature (M2) — View Task 4: resize box clamps children
- [x] Headless GUI smoke test (editor/tests/test_editor_smoke.py)
- [x] Manual test report received (`TEST_REPORT.md`): 7/11 pass on `m2-canvas`; 4 need sync-down from `m2-editor-polish` (I0, I1, I3 fixes)
- [ ] Grouping selected nodes from inside an opened child box (`make_box` on child canvas)
- [ ] Node styling: dots removed (PinCircleRadius=0), rounded corners, open boxes green-tinted, resizable with size label
- [ ] Phase 3 — Store (round-trip and atomic save work; `merge` is clock-ordered with tombstones, but membership `remove` is deferred until observed-remove lands)
- [ ] Phase 4 — Graph (hypergraph layer; groups as hyperedges)
- [ ] Phase 5 — Perspectives (per-node renderers, pane forms)
- [x] Fixture repaired and Phase 1 repeated (UUID canvas ids, `test_fixture.py`, symlink, copied per test)
- [x] Test rework Tasks 1–4 done (requirements index, harness targets, fixture repair, tier split — unit tier 34, acceptance tier 1, total 35)
- [x] Test rework Task 5 done (acceptance tier on a session copy of the fixture — acceptance tier 5, total 39)
- [x] Test rework Tasks 6–7 done (editor actions; dynamic default layout for fresh canvases — unit tier 44, acceptance tier 5, total 49)
- [x] Test rework Task 8 done (entry point: `python -m editor`, folder resolution CLI > env > `.env` > cwd as `editor.entry.resolve_folder` — unit tier 48, acceptance tier 5, total 53)
- [x] Test rework Task 9 done (ordered editor-session acceptance tier on one shared `live_folder` copy; weak isolation proven by the solo-run probe — unit tier 48, acceptance tier 10, total 58)
- [x] Test rework Task 10 done (M3 semantics: `apply(document, op)` validates and records clock/actor; `merge(a, b)` is clock-ordered with tombstones and deduped list unions — unit tier 59, acceptance tier 10, total 69)
- [x] Test rework Task 11 done (testing discipline in `AGENTS.md`, manual Gherkin checklist in `MANUAL_TESTS.md` — unit tier 59, acceptance tier 10, total 69)
- [x] Test rework final review fix wave done (deferred `remove`, child-canvas saves, seeded fixture positions, window gestures wired, docs corrected — unit tier 62, acceptance tier 10, total 72)
- [x] Branch split (2026-11-03): `m2-canvas` frozen at `46c9108` and fast-forwarded to `main`; active work continues on `m2-editor-polish`
- [x] Tab architecture implemented (2026-11-04): Root tab (non-closable), open boxes in new tabs with own canvas state
- [x] Tab lifecycle functions: `_open_box_tab()`, `_close_box_tab()`, `_switch_to_tab()`, `_dispatch_tab_event()`
- [x] Tab handlers updated to use active tab state: `_redraw()`, `_on_mouse_release()`, `_on_add_note()`, `_on_add_box()`, `_handle_global_double_click()`, `_on_note_edit()`, `_bind_resize_handler()`
- [x] Tab bar positioned below toolbar
- [x] Tab close callback API fix (2026-11-05): Removed non-existent `set_tab_close_callback()` API call; tab closing now handled natively via dearpygui's `closable` flag

## Branches (sync point 2026-11-03)

| Branch | Owner | Purpose | Head at split |
|--------|-------|---------|---------------|
| `main` | shared | integration | `46c9108` |
| `m2-canvas` | user (their copy) | manual Gherkin pass | `46c9108` |
| `m2-editor-polish` | agent | GUI fixes listed in `NEXT_STEPS.md` | branched from `46c9108` |

## Decided

| Decision | Date | Source |
|----------|------|--------|
| The project document is the root; the hypergraph is a layer inside it | 2026-10-30 | user |
| The user chooses how each node is represented; pane form is secondary | 2026-10-30 | user |
| Editor is not built around the hypergraph | 2026-10-30 | user |
| Expand/collapse is view state, elements are not copied | 2026-10-30 | proposed, pending approval |
| Security is out of scope; node types may call the OS freely | 2026-10-30 | user |
| Work top-down, small steps, model + test before UI | 2026-10-30 | user |
| A folder is a canvas; expanding a folder node draws that folder's own canvas inside the parent | 2026-10-30 | user |
| Library = A (editor-first extraction) + C's habit (model is the contract) | 2026-10-30 | user |
| Layout lives in a hidden `.canvas/` inside the viewed folder | 2026-10-30 | proposed, pending veto |
| DearPyGUI 2.3.1 works on Python 3.13 inside a venv; the system Python is externally managed | 2026-10-30 | verified |
| A group is a **box**: closed box = node, open box = container with members, boxes nest | 2026-10-30 | user |
| A box is an **environment**: nested boxes are nested scopes; a pane is an outer scope | 2026-10-30 | user |
| Open/closed and frame/place are **persisted** on the box, with a per-pane override | 2026-10-30 | user |
| **Relation is an element**, with 2+ members; hyperedge = more than two | 2026-10-30 | user |
| **Plateau = `$HOME`**, the prime canvas; the relation chain stops there | 2026-10-30 | user |
| Notes are virtual but persistent, with global uuid ids, stored in `.canvas/` | 2026-10-30 | user |
| Elements get a universal id; URI is only the address | 2026-10-30 | user |
| Storage direction: CRDT (`cr-sqlite` candidate), ops through one `apply(op)` | 2026-10-30 | user |
| `uri` is one dimension among many; the id is the identity | 2026-10-30 | user |
| Portals address elements by **id**, so any element can be seen on another canvas | 2026-10-30 | user |
| A pane carries its own box states (`pane.open`), saved with the setup; two panes = two readings | 2026-10-30 | user |
| N-ary relations meet at the relation's own position (junction = the element itself) | 2026-10-30 | our call |
| `canvas_id` is a UUID; unsaved folders use `uuid5(CANVAS_NAMESPACE, absolute path)` | 2026-10-30 | our call |
| Only folder boxes expand in M1; hand-made boxes stay one node until M2 | 2026-10-30 | our call |
| `is_symlink` field kept on `Entry` for future portal nodes | 2026-10-30 | user |
| **Keep `m2-canvas` as-is (option 3)** | 2026-10-30 | user choice |

## Open

- Test rework strategy: requirements-first rewrite, repair-and-extend, or plan-as-written (2026-11-02).
- Fixture is broken: non-UUID `canvas_id`s make `load()` raise `ValueError`; no `test_fixture.py` was committed.
- `merge.py` now implements clock-ordered `apply`/`merge` with tombstones, but `apply()` is still not wired into canvas writes (next M3 task).
- Storage format and the "several programs, one object" problem (M3).
- M2 plan (canvas + DearPyGUI) — new task, to be written with `writing-plans`.

## Analysis & Optimization (2026-11-04)

- [x] Superpowers skills analyzed (17 total skills documented)
- [x] AGENTS.md compared with superpowers workflows
- [x] Token reduction plan created (~700-900 tokens potential savings)
- [x] Modification plan prepared (Phase 1-5)
- [x] Usage scenarios documented (building, bugfix, parallel, review, wrong session)
- [x] Backup created: `docs/AGENTS.md.backup`
- [x] Analysis document: `docs/superpowers-analysis.md`
- [x] User approval received for AGENTS.md modifications
- [x] Phase 2: Remove duplication (global-rules, git discipline, answers section)
- [x] Phase 3: Add superpowers core (skills invocation, priority, red flags)
- [x] Phase 4: Add platform references
- [x] Phase 5: Test and verify token reduction — 79 tests passed