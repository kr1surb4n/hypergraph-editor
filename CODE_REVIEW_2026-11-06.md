# Code Review — Merge & Step-by-Step Project Review (2026-11-06)

## Snapshot

- Branch: `main`, merge commit `c478ef8`.
- Merge: `m2-editor-polish` was 33 commits ahead and 0 behind `main`; fast-forwarded, then the local branch was deleted.
- Tests: **83 passed** on the merged tree.
- Real startup: `python -m editor <folder> --headless --frames 2` exits **0**.
- Method: read every source module, the unit/acceptance tests, and the state/manual docs; ran targeted headless probes for each suspected defect.

## Verdict

The model/storage core is clean and the `editor/actions.py` seam is the right shape. The weak point is the tab layer: it duplicates the root view, contains a reproducible reopen crash, and does not match the inline-container design. Group boxes are still not containers. Tests and state docs have drifted from the code.

---

## Step 1 — Layering and dependencies

**Working well**

- `hypergraph_easy` is UI-free; only `editor` imports DearPyGUI.
- `editor/actions.py` is a small, testable seam between gestures and the canvas.
- `Canvas` keeps document + box view state; the GUI never reaches into private helpers except through actions.

**Issues**

- `merge.py` is implemented but not imported anywhere (`grep` finds only tests). The design says every write goes through `apply(op)`; the editor still writes whole sidecars. This is the agreed M3 gap, not a surprise, but it must stay visible.
- The tab layer keeps one `containers` map on the shared canvas, so per-view state cannot diverge between tabs.

## Step 2 — Model and canvas

**Working well**

- Stable UUID5 ids from the canvas id + relative path; deterministic layout for fresh folders.
- `open`/`close` persist `representation`; `visible()` yields open boxes plus their children.
- Nested open boxes now accumulate the full container offset (regression test added).
- Hidden entries are marked, not dropped; symlinks never followed.

**Issues**

- **Group boxes are not containers.** `make_box()` adds a box with `members` but leaves the members as top-level elements; `open` on a free box creates no `containers` entry. Probe: `visible()` returns `box + a.txt + b.txt`, `containers == {}`. "Add Box" therefore adds a node, it does not visually group. This is the planned M2 container work.
- `owner_of()` only scans `self.loaded`. Calling library methods on a child canvas can miss elements that live one level deeper; the GUI only calls them on the root, so this is an API caveat.
- Two boxes pointing at the same folder share one child canvas; `_find_container_box()` returns the first, so drag/clamp can use the wrong box. Edge case.
- `visible()` deep-copies every element on every redraw. Fine for small folders, linear cost on large ones.

## Step 3 — Storage and identity

**Working well**

- Atomic sidecar write: temp file + `os.replace`.
- Sidecar wins over disk for the same path; disk decides `missing`; unknown top-level keys survive.
- Fingerprint repair reattaches renamed files and marks vanished ones.
- `save_canvas()` saves open children before the parent.

**Issues**

- `store.load()` calls `json.loads()` with no guard (`store.py:64`). A corrupt sidecar crashes startup instead of falling back or reporting the file.
- No locking or conflict detection: two editors on one folder are last-writer-wins. M3 territory, but worth stating in the docs.
- `save_canvas()` rewrites every loaded child even when unchanged; combined with resize saving on every event, this is avoidable disk churn.

## Step 4 — Merge layer (M3)

- Clock-ordered `apply`/`merge`, tombstones, deduped unions, and unknown-key preservation are covered by unit tests.
- `remove` is deliberately deferred (`NotImplementedError`).
- Not wired into the editor. Treat M3 as unstarted integration work, not a finished layer.

## Step 5 — Actions and entry point

**Working well**

- `drag`, `edit_note`, `open_box`, `close_box` fail loudly on unknown ids and wrong kinds.
- `make_box` rejects fewer than two members.
- Notes and relations use `free:<id>` and never become `missing`.

**Issues**

- **CLI flag parsing is order-sensitive.** `editor/__main__.py:39` filters only tokens starting with `--`, so `python -m editor --frames 2 /path` treats `2` as the folder. The `--frames` value must be consumed with its flag.
- `resolve_folder()` returns any path unchecked; a typo silently opens an empty canvas instead of reporting "not a folder".
- The `--help` path is display-free and clean; keep that property.

## Step 6 — GUI adapter

**Fixed in this cycle**

- Box tabs are created with `parent="tab_bar"` and per-tab node tags.
- One tagged theme per node kind and one shared resize registry: item count is flat across redraws.
- `_absolute_draw_pos()` walks the whole container chain.
- `_reconcile_tabs()` drops state for closed tabs, closes their boxes, and falls back to a remaining tab.

**Open issues**

- **P0 — duplicate tab crash.** Open a box (tab created), switch to root, double-click the box to close it (tab stays), then double-click to reopen: `_open_box_tab()` creates a second tab with the same tag. Probe: raises `Error: [1009] No container to pop`; the tab bar ends with `['root', 'tab-<id>', 'tab-<id>']` and state has one entry. `_open_box_tab()` needs an "already exists → switch and redraw" branch, and closing a box should close its tab.
- **P1 — every tab shows the root canvas.** `_open_box_tab()` stores `tab_state["canvas"]` (root) in the new tab, not the box's child canvas. The tab is a duplicate root view, not the box's contents. This contradicts the tab log's "own child canvas" claim.
- **P1 — Add Box inside an open child box is offset.** `canvas.loaded` is keyed by `canvas_id` (`canvas.py:202`), but `_on_add_box()` looks up `canvas.elements.get(box_id)` with that key (`window.py:614-620`). Probe: child at absolute (150,150) is stored at (150,150) instead of relative (50,50); the new group box is placed one outer-box offset too far.
- **P1 — closing a box leaves its tab.** `_handle_global_double_click()` closes the box and redraws, but does not remove/close the matching tab. This is the first half of the P0 sequence.
- **P2 — resize persistence is visual-only after redraw.** `_draw_node()` records `presentation.w/h` but never applies them to the node. DPG 2.3.1 has no `set_item_rect_size`, but `set_item_width`/`set_item_height` exist. Verify on a real display whether a resized box keeps its size after a redraw.
- **P2 — resize saves on every event.** `_on_node_resize()` calls `save_canvas()` for each resize event; `save_canvas()` writes every loaded child. Debounce or save on release.
- **P2 — dead code and stale comments.** `_close_box_tab()` (101-120) and `_dispatch_tab_event()` (125-140) are never called; `_STATE["editor"]` (654) is written but never read; the comment at 666-670 still describes a close handler that does not exist.
- **P2 — O(n) work on every release.** `_on_mouse_release()` scans all drawn nodes on every mouse release, including toolbar clicks.

## Step 7 — Tests

**Working well**

- Clear unit/acceptance split; acceptance runs on a session copy of the fixture.
- The regression tests added this cycle genuinely fail without their fixes (leak measured growing; nested test 60 vs 160; reconcile no-op test).
- Actions/entry/store/merge have focused tests.

**Issues**

- **Orphan smoke tests.** `tasks.sh` collects only `hypergraph-easy-library/tests`; `editor/tests/test_editor_smoke.py` is never run. It also uses the unregistered `smoke` marker, runs without `--headless`, and treats a timeout as success.
- **Placeholder test.** `test_global_double_click_resolves_box_element()` is `pass` (`test_window.py:8-15`). It cannot fail.
- **Tautological test.** `test_get_selected_nodes_returns_internal_ids_and_alias_resolves_them()` mocks `dpg` and then tests the mock's mapping (`test_actions.py:154-201`); it does not exercise `_on_add_box`.
- **Source-grep tests.** The toolbar and note-width tests assert strings in `window.py` (`test_window.py:28-46`, `54-67`). They are brittle and do not prove runtime behaviour.
- **Coverage gaps.** No test covers `_on_add_box` coordinate conversion, duplicate-tab reopen, or box-close tab cleanup.
- No coverage tool is installed, so the "83 passed" number says nothing about line coverage.

## Step 8 — Docs and repo hygiene

**Issues**

- `PROJECT_STATE.md` is stale: the branch table still lists `m2-editor-polish`, dead tab functions are marked done, the "Open" items are resolved, and the phase note still says core features are broken.
- `NEXT_STEPS.md` still says "Now — Tab Verification" and points at a branch that no longer exists.
- `MANUAL_TESTS.md` describes inline expansion (box disappears, children appear in place) while the code opens a tab; the manual pass would check the wrong behaviour.
- `TEST_REPORT.md` still says "sync down and retest".
- No README; the repo root carries many scratch files (`INSTRUCTIONS_I*.md`, `IMPLEMENTATION_PLAN.md`, `ISSUES.md`, `TEST_REPORT.md`, `CODE_REVIEW_*.md`).

---

## Findings at a glance

| ID | Severity | Finding | Where |
|----|----------|---------|-------|
| P0-1 | P0 | Reopening a box while its tab exists raises `No container to pop` and duplicates the tab | `window.py:147-175`, `:551-559` |
| P1-1 | P1 | Every tab shows the root canvas, not the box's child canvas | `window.py:152`, `:161-175` |
| P1-2 | P1 | Add Box inside an open child box uses absolute coords (offset by outer box) | `window.py:612-620`, `canvas.py:202` |
| P1-3 | P1 | Closing a box leaves its tab behind | `window.py:551-555` |
| P1-4 | P1 | Group boxes are not containers; members stay visible | `actions.py:23-38`, `canvas.py:140-151` |
| P1-5 | P1 | `--frames N` value can be mistaken for the folder; paths not validated | `editor/__main__.py:39`, `entry.py:35-48` |
| P1-6 | P1 | GUI smoke tests are never collected | `tasks.sh`, `editor/tests/test_editor_smoke.py` |
| P1-7 | P1 | Placeholder / tautological / source-grep tests | `test_window.py:8-67`, `test_actions.py:154-201` |
| P2-1 | P2 | Resize may not survive a redraw visually | `window.py:180-223`, `:293-326` |
| P2-2 | P2 | Save on every resize event; writes all loaded children | `window.py:326`, `actions.py:70-74` |
| P2-3 | P2 | Dead tab functions and stale comments | `window.py:101-140`, `:654`, `:666-670` |
| P2-4 | P2 | Corrupt sidecar JSON crashes startup | `store.py:64` |
| P2-5 | P2 | `merge.apply` not wired; no conflict detection | `merge.py`, whole write path |
| P2-6 | P2 | Stale state/manual docs; no README | `PROJECT_STATE.md`, `NEXT_STEPS.md`, `MANUAL_TESTS.md`, root |

## What is working well

- Layer direction and the action seam.
- Deterministic ids, atomic save, sidecar merge, fingerprint repair.
- Acceptance tier on a session copy; ordered scenarios documented.
- The three fixes from this cycle: tab creation, draw-resource reuse, nested offsets, tab-close reconciliation.
- Comments explain intent, and error paths fail loudly in the action layer.

## Recommended order

1. **Decide the container architecture**: tabs vs inline expansion. It blocks P1-1, P1-3, P1-4.
2. **Fix P0-1** (small): if the tab tag exists, switch to it instead of creating it; close the matching tab when a box closes.
3. **Fix P1-2** with a test: subtract the container box's absolute origin when converting to child-canvas coords.
4. **Fix P1-5**: parse flags with their values; reject a missing/non-folder path with a clear message.
5. **Fix P1-6/P1-7**: move or delete the orphan smoke tests; replace the placeholder and tautological tests with behaviour tests.
6. **Wire `merge.apply`** or explicitly mark M3 integration as not started.
7. **Refresh state/manual docs** and decide whether the scratch files belong in the repo.

## Verification commands used

```bash
./tasks.sh test                                  # 83 passed
PYTHONPATH=hypergraph-easy-library/src ./.venv/bin/python -m editor /tmp/opencode/hgtest --headless --frames 2
./.venv/bin/pytest hypergraph-easy-library/tests -q --collect-only
```
