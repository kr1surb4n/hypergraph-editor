# Task: final review fix wave — merge, child saves, window wiring, docs

## User Prompt
> You are a subagent spawned by another session. You are applying the whole-branch
> final review's findings in ONE fix wave. Work in
> `/home/kris/00___Castle/07__WorkShops/hypergraph`, branch `m2-canvas`, tree clean at
> `882b71e`. Do all parts, in order, running `./tasks.sh test` after each part. Do not
> touch anything not listed here. Do not dispatch subagents.
>
> [Parts 1–5 and the four commits, as given in the task brief.]

## Plan Reference
- `.superpowers/sdd/2026-11-02-test-rework/progress.md` (task-7 default layout, task-9/10/11 session tests)
- Design §12 (clock-ordered merge; observed-remove deferred to M3)
- `docs/superpowers/specs/2026-11-02-test-requirements.md` (R7, R21, R25–R28)
- `MANUAL_TESTS.md` scenarios 1–5

## Actions Taken

### Part 1 — `merge.py`: defer `remove`
1. Replaced the docstring paragraph about membership removal with the honest deferral text
   (observed-remove with M3 wiring, element deletion uses tombstones).
2. Renamed `_validated` → `_validate_op`, return type `None`, called as a statement;
   `value` now required for `set`, `add` and `remove`.
3. In `apply`, after `_validate_op(op)` and before touching `document`, raise
   `NotImplementedError` for `remove`.
4. Deleted `_remove_member`; the set/add branch no longer has a remove fallback.
5. Updated the `apply` docstring (field/value for set/add, neither for delete, remove deferred).
6. Tests: renamed `test_apply_add_and_remove_member` → `test_apply_add_dedupes_member`
   (double-add kept); added `test_apply_remove_is_deferred` (R25) and
   `test_merge_does_not_mutate_inputs` (R26, `deepcopy` imported).
7. `./tasks.sh test` → 71 passed (61 unit / 10 acceptance).

### Part 2 — save child canvases reached through an open box
1. `canvas._child_canvas`: local `from .store import load`, `child = load(path)`
   (avoids the module cycle and keeps the child's saved id/state).
2. `editor/actions.py::save_canvas`: save every `canvas.loaded` child, then the canvas.
3. Added `test_edits_inside_an_open_box_are_saved` (R21) to `test_actions.py`.
4. The prescribed `load` change surfaced two stale assumptions: `test_canvas.py::test_open_shows_members_at_box_origin_and_close_restores`
   and `test_m1_acceptance.py::test_m1_acceptance` built the child canvas without a sidecar,
   and `load` lays a sidecar-less folder out on the default grid (R20). Both now save a
   sidecar for the child first (`save(Canvas.build(sub))`), pinning it at the origin so the
   tests still measure the box offset alone. No assertion was weakened.
5. `./tasks.sh test` → 72 passed (62 unit / 10 acceptance).

### Part 3 — real positions in the committed fixture
1. Ran the given seed snippet with `.venv/bin/python` from the repo root:
   `Canvas.build(root, canvas_id="1111…")`, `apply_default_layout`, `save`.
   Wrote 9 records; `.hidden` stays at (0,0) because layout skips hidden elements.
2. `test_editor_session.py`: module docstring now says the solo probe sees `490.0`, not
   `610.0`; scenario 1 comment says the sidecar pins `readme.md` at (490, 50); scenario 2
   asserts `610.0`.
   **Deviation:** the brief assumed `readme.md` at (50, 50) (170 after +120). The seed
   snippet sorts by uri, so `img.png` is first and `readme.md` lands at 490; +120 is 610.
   The seed snippet was followed as authoritative.
3. `./tasks.sh test` → 72 passed; solo probe fails as designed with `assert 490 == 610.0`.

### Part 4 — wire the window to `editor/actions.py`
1. Rewrote `editor/window.py` as a thin DearPyGUI adapter: `_STATE`, `_draw_node`,
   `_bind_double_click`, `_redraw`, `_on_mouse_release`, `_on_node_double_click`,
   `_on_add_note`, `_on_add_box`, `_on_right_click`, `open_canvas`, `_build_viewport`.
2. `editor/__main__.py`: viewport title `"Hypergraph Editor"`, `try/finally` around
   `open_canvas`/`setup`/`show`/`start` so `destroy_context()` always runs.
3. Smoke test initially failed twice:
   - `dpg.popup(editor, mousebutton=…)` binds a clicked handler, which DPG 2.3.1 rejects on
     `mvNodeEditor` ("inapplicable handler: mvClickedHandler").
   - Binding the same popup to the window fails the same way.
   Replaced with a popup window (`tag="canvas-menu"`, `show=False`) opened from a global
   `dpg.add_mouse_click_handler(button=dpg.mvMouseButton_Right)`; the release handler lives
   in the same `dpg.handler_registry()`.
4. Headless checks (scratch scripts under `/tmp/opencode`, deleted after):
   - draw: 9 nodes at their saved positions; simulated +30/+10 drag saved as (80, 260).
   - double-click `sub_a`: sidecar says open, 12 nodes drawn; second click: closed.
   - grouping two selected nodes saves a `group` box with both member ids.
   - `xvfb-run -a timeout 5 .venv/bin/python -m editor …/fixture_folder` → exit 124, no traceback.
   - `.venv/bin/python -m editor --help` → exit 0.
5. `./tasks.sh test` → 72 passed.

### Part 5 — documentation corrections
1. `AGENTS.md`: test command is `./tasks.sh test`; testing discipline names the full
   `hypergraph-easy-library/tests/{unit,acceptance}/` paths; file now ends with a newline.
2. `tests/acceptance/conftest.py`: the shared-copy comment now says earlier saves are meant
   to be seen, not that no state leaks.
3. `docs/superpowers/specs/2026-11-02-test-requirements.md`: intro says every test carries a
   one-line `# R#:` comment (not a docstring prefix).
4. `MANUAL_TESTS.md`: added the line about the fixture's saved positions and the fresh grid.
5. `./tasks.sh test` → 72 passed (62 unit / 10 acceptance).

## Errors & Solutions
| Error | Solution |
|-------|----------|
| `test_canvas` R7 and `test_m1_acceptance` failed after `_child_canvas` switched to `load` (child at box + grid offset) | Pinned the child canvas at the origin by saving a sidecar in each test; assertions unchanged, R7 still measures the box offset |
| `dpg.popup(editor_tag, mousebutton=…)` → `Item Handler Registry includes inapplicable handler: mvClickedHandler` | Popup cannot bind to a container in DPG 2.3.1; use a `popup=True` window opened by a global right-click handler |
| `dpg.popup(window_tag, mousebutton=…)` → same error | Same fix as above |
| `dpg.add_mouse_click_handler(...)` at root → `Parent could not be deduced` | Put the global click and release handlers inside `with dpg.handler_registry():` |
| `assert 170.0` from the brief would fail | Seed layout puts `readme.md` at 490, not 50; expectation is 610.0, documented above |

## Verification
- `./tasks.sh test` (Part 1) → `71 passed in 0.06s`
- `./tasks.sh test-unit` (Part 1) → `61 passed, 10 deselected`
- `./tasks.sh test-acceptance` (Part 1) → `10 passed, 61 deselected`
- `./tasks.sh test` (Part 2) → `72 passed in 0.07s`
- `./tasks.sh test-unit` (Part 2) → `62 passed, 10 deselected`
- `./tasks.sh test-acceptance` (Part 2) → `10 passed, 62 deselected`
- fixture seed → 9 records: `sub_empty 50 250`, `run.sh 50 150`, `img.png 50 50`,
  `.hidden 0 0`, `note.txt 270 50`, `readme.md 490 50`, `sub_unreachable 270 250`,
  `sub_a 270 150`, `sub_c 490 150`
- `./tasks.sh test` (Part 3) → `72 passed in 0.06s`
- `.venv/bin/pytest …/acceptance -q -k test_2_drag_persisted` → `AssertionError: assert 490 == 610.0`, `1 failed, 9 deselected` (by design)
- `xvfb-run -a timeout 5 .venv/bin/python -m editor …/fixture_folder` → `xvfb exit=124` (no traceback)
- `.venv/bin/python -m editor --help` → usage line, `help exit=0`
- headless adapter checks → `drawn nodes: 9`, `saved pos: 80.0 260.0`, `note count: 1`, `OK`;
  `open: open`, `visible after open: 12`, `closed: closed`, `groups saved: 1`, `OK`
- `./tasks.sh test` (final) → `72 passed in 0.06s` (62 unit / 10 acceptance)

## Files Touched
- `hypergraph-easy-library/src/hypergraph_easy/merge.py` — deferred `remove`, `_validate_op`, `_remove_member` deleted
- `hypergraph-easy-library/tests/unit/test_merge.py` — renamed add test, deferred-remove and no-mutation tests
- `hypergraph-easy-library/src/hypergraph_easy/canvas.py` — `_child_canvas` loads the child
- `editor/actions.py` — `save_canvas` saves loaded children first
- `hypergraph-easy-library/tests/unit/test_actions.py` — open-box drag save test
- `hypergraph-easy-library/tests/unit/test_canvas.py` — child sidecar pins the R7 child at the origin
- `hypergraph-easy-library/tests/acceptance/test_m1_acceptance.py` — same pinning for the M1 walk
- `hypergraph-easy-library/tests/fixture_folder/.canvas/canvas.json` — 9 seeded positions
- `hypergraph-easy-library/tests/acceptance/test_editor_session.py` — 490/610 expectations and comments
- `editor/window.py` — rewritten as the DearPyGUI adapter
- `editor/__main__.py` — viewport title, `try/finally` context teardown
- `AGENTS.md` — test command and tier paths, trailing newline
- `hypergraph-easy-library/tests/acceptance/conftest.py` — shared-copy comment
- `docs/superpowers/specs/2026-11-02-test-requirements.md` — `# R#:` comment claim
- `MANUAL_TESTS.md` — fixture positions / fresh grid note

## Next Steps
- M3: wire every canvas write through `apply` and land observed-remove, then restore the
  `remove` op.
- Manual checklist: run the five editor scenarios in `MANUAL_TESTS.md` with a real window.
- Consider reusing one item-handler registry per element instead of one per node per redraw.
