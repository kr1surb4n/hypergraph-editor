# Work Log — Task: Test hygiene (orphan smoke, placeholder, tautologies, source-grep) (2026-11-08)

Follow-up to the project-state review, backlog item 1 and CODE_REVIEW_2026-11-06
recommendation 5 (P1-6/P1-7).

## What was asked

"Do 1" — move or delete the orphan `editor/tests/test_editor_smoke.py`; replace
the placeholder and tautological tests; retire the source-grep tests.

## What was found (systematic debugging)

The smoke tier, once actually collected, caught a real bug:

- `--headless --frames N` segfaults (SIGSEGV). Faulthandler pinpointed
  `render_dearpygui_frame` (dearpygui.py:9484).
- Minimal repro: DearPyGUI 2.3.1 `render_dearpygui_frame()` with **no viewport**
  segfaults; with an unshown viewport it aborts on a GLFW assertion
  (`window != NULL` at glfw/src/window.c:479). Only the full
  create_viewport → show_viewport path is supported.
- History: `work_logs/2026-11-03_23-36_headless-gui-smoke-test.md` already
  recorded "render_dearpygui_frame segfault in headless", and the test was
  changed to "run editor normally with timeout" — treating both a timeout and
  early death as success.

## What was done

1. Moved the smoke tests into the collected tree:
   `hypergraph-easy-library/tests/smoke/test_editor_cli_smoke.py` (marker
   `smoke` registered in the library's pyproject). The honest contract now:
   `--help` exits 0 with a usage line; the orphan file is deleted with the
   whole `editor/tests/` directory.
2. Guarded `--headless` (user decision): before any DPG import, `__main__`
   prints an explicit unsupported message to stderr and exits 1, so it can
   never segfault. The smoke test was written RED (segfault, -11) first, then
   the guard made it GREEN.
3. Replaced the placeholder test:
   `test_global_double_click_resolves_box_element` (pass-only) → two behaviour
   tests of `_handle_global_double_click`: a closed folder box opens its tab;
   a hand-made box toggles open/closed. DPG rects are zero-sized without a
   render pass (which segfaults), so the layout output (mouse pos, rect min,
   rect size) is faked while the handler's own hit-test logic runs for real.
4. Replaced the two source-grep tests with runtime behaviour tests:
   `open_canvas` builds a real toolbar group with the three buttons and hosts
   the tab bar inside the editor child window; the drawn note input reports
   `width=180` via `get_item_configuration`.
5. Deleted the tautological alias-mapping test in `test_actions.py`; real
   coverage exists in `test_add_box_creates_a_group_box_for_two_selected_notes`
   ( drills `_on_add_box` → `_selected_member_ids`).

## Mutation checks (proof each new test can fail)

- Hit-test disabled (`if False:`) → both double-click tests red.
- Toggle branch swapped (open ↔ close) → toggle test red.
- Toolbar tag renamed → toolbar test red.
- Note width 180 → 0 → note width test red.
All mutations were reverted (`git checkout -- editor/window.py`).

## Verification

- `./tasks.sh test` → **124 passed** (122 + 2 smoke) fresh after both commits.

## Commits

- `872dae9` test(smoke): collect the CLI smoke tier and guard --headless against the DPG segfault
- `a527135` test: replace placeholder, tautological and source-grep tests with behaviour tests

## Notes for later

- In-process rect-based behaviour needs the fake-layout seam above; real
  rendered passes need X (see the segfault finding). The old shift that worked
  before (xvfb probes) is documented in work_logs/2026-11-03 logs.
- `--frames` is parsed but now unused (it only mattered for headless mode).
