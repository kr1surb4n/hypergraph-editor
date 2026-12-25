# NEXT_STEPS.md — Active Queue

Only the immediate work. Completed items move to `PROJECT_STATE.md`.

**Handoff for new session:** `docs/HANDOFF_2026-11-11-filesystem-cards.md` + `docs/superpowers/specs/2026-11-11-plan-3-notes-edit-resize-design.md` + `docs/superpowers/specs/2026-11-11-mime-preview-design.md` + `docs/superpowers/specs/2026-11-12-canvas-portal-scaffolding-design.md` + `docs/superpowers/specs/2026-11-12-image-display-design.md` + `docs/superpowers/specs/2026-11-13-portal-placeholder-frames-design.md` + `docs/superpowers/specs/2026-11-14-properties-representation-design.md` + `docs/superpowers/specs/2026-11-13-canvas-helper-styling-design.md` + `docs/superpowers/specs/2026-11-14-portal-set-target-design.md` + `docs/superpowers/specs/2026-11-16-portal-open-in-place-design.md` (branch `secondary-main`, 380 tests passing; portal open-in-place projection slice complete, manual DPG UI smoke not run).

## Next (pick one, step by step)

- **1. Canvas/portal UI/behavior — deferred slices:** 4) proxy resolution/mirroring, 5) mutability gates/copy-on-write, 6) cycle guards. Current: Enter navigation + breadcrumbs (Slice 2) and open-in-place projection with independent inner pan/zoom, live read-only embedded view, portal-local camera persisted in `view_state.projection`, and resize-handle/portal-menu routing (Slice 3). No projected-item interaction, proxy resolution/mirroring, mutability enforcement/copy-on-write, cycle guards, or double-click enter.
- Deferred (keep consistent): **#4 local `.canvas` images**. Targeted `editor/` & `hypergraph_easy/*` vs current comparison remains a follow-up as before.

## Completed — Portal open-in-place projection (Slice 3, 2026-11-16)

- ✅ Portal context-menu toggle **Open in place** / **Close projection** (`set_portal_projection`, reversible view-local command applied in `SceneState`; projection state/camera normalized and persisted in `portal.view_state.projection`). When open and target is a valid folder canvas, renders a live, read-only embedded projection inside the portal frame (target listing merged with saved `.canvas`), clipped to inner content, with independent portal-local pan/zoom (inner wheel/drag routed, camera persisted) while resize handle wins and portal menu remains available; projected items are not interactive. Unset/missing/non-directory targets show clear in-frame status. DPG-free helpers in `workspace_shell_dpg.portal_projection`; adapter-side projected scene load/cache/render and input routing. No proxy resolution/mirroring, mutability gates/copy-on-write, cycle guards, or double-click enter. Spec/plan `67241d9`; implementation `ed50cac`, `d863601`, `fb1e307`, `c6937c2`, `8a38b73`, `73e2243`. `./tasks.sh test` → **380 passed** (manual DPG UI smoke not run, non-interactive environment).

## Completed — Portal enter/navigate + breadcrumbs (Slice 2, 2026-11-16)

- ✅ Portal menu **Enter** intent (`enter_portal`) navigates into a set folder-canvas target: resolves relative path against current canvas folder (`resolve_portal_target_folder`), persists current canvas, pushes breadcrumb trail, loads destination scene/canvas/proxies, clears caches, resets camera/history, and renders clickable breadcrumbs for back/jump navigation. Unset/no-target or missing/non-directory destination shows a clear message and stays put. DPG-free helpers in `workspace_shell_dpg.navigation` with unit tests; adapter-edge UI/state wiring; filesystem read-only except `.canvas`. No proxy resolution/mirroring, mutability gates/copy-on-write, cycle guards, or double-click enter. Implementation `71797b4` (+ `5db9ad6` tracked non-test `.canvas` sidecar cleanup). `./tasks.sh test` → **360 passed** (manual DPG UI smoke not run).

## Completed — Portal set/pick target (Slice 1, 2026-11-14)

- ✅ Portal “Set target…” dialog (intent `edit_portal_target`) with path text field (prefilled) + Browse directory picker; browsed absolute paths converted via `os.path.relpath(..., state["folder"])`, typed treated as relative, `..` and non-existent paths allowed, no existence/permission validation. Confirm stores trimmed path as `{"path":"<relative>","kind":"folder_canvas"}`; empty/whitespace clears to stub `{"canvas_id":"stub","kind":"placeholder"}`; other portal fields preserved. Portal hints/Inspect show path or “No target”. Reversible view-local `set_portal_target` command applied in `SceneState`; persistence normalization/round-trip preserved. No navigation/enter, open-in-place projection, breadcrumbs, proxy resolution/mirroring, mutability gates/copy-on-write, or cycle guards. Spec/plan `450cb2e`; implementation `7493bbe`, `96c4430`, `1ae9832`, `1eaff0f`, `700fdc7`. `./tasks.sh test` → **357 passed** (manual DPG UI smoke not run).

## Completed — Canvas-only saved helper styling (2026-11-13)

- ✅ Distinct styling for canvas-only saved helpers (not folder files, persisted in `.canvas/`): **virtual notes** warm/amber frame and **portal placeholders** cool teal/blue-green frame (replacing prior portal palette), each distinct from the other and from unchanged neutral folder-backed/regular cards, with consistent selection highlight. UI-only (`adapter_dpg.py` render); no behavior/persistence/command/content changes. Spec/plan `4588a22`; implementation `83c1508`. `./tasks.sh test` → **350 passed** (manual DPG UI smoke not run).

## Completed — MIME-aware Preview representation (2026-11-11)

- ✅ Read-only MIME-aware `preview` representation for file-backed file/folder cards (`PREVIEW_SPEC`, `default_registry`), pure helper `workspace_shell_dpg.preview` (stdlib `mimetypes` + no-NUL UTF-8 sniff for unknown MIME, UTF-8 `errors="replace"`, cap 16 KB/200 lines with `… (truncated)`), adapter render via wrapped/clipped layout and session cache keyed by `(path, mtime_ns, size, 16384, 200)`. Filesystem read-only; preview content never persisted. Commits: `29134f3`, `be596ca`, `dd03ef8`. `./tasks.sh test` → **296 passed** (manual DPG UI smoke not run).

## Completed — Image display representation (2026-11-12)

- ✅ Read-only `image` representation (`IMAGE_SPEC`, id `image`, label "Image") for image-candidate file-backed files via existing `set_representation`/persistence (defaults unchanged). Pure `workspace_shell_dpg.image_preview` detects/decodes raster **png, jpg/jpeg, gif (static first frame), webp, bmp** with Pillow and renders **SVG best-effort** when a supported renderer is available, computes cover/fill UVs (aspect-preserving crop), and returns clear in-card fallback lines when unavailable/unreadable/unsupported/decode-failed or no SVG renderer. Adapter caches decoded textures by `(resolved_path_str, mtime_ns, size)`, draws with `draw_image`/cover UVs, recomputes UVs/draw rect on resize/zoom without re-decode, and replaces/deletes superseded textures (session scope). Filesystem read-only; decoded pixels/textures never persisted; no new Dispatcher commands. Commits: `1abc18a`, `bb85332`, `f0c82b0`, `42da7af`. `./tasks.sh test` → **318 passed** (manual DPG UI smoke not run).

## Completed — Properties/attributes representation (2026-11-13)

- ✅ Read-only `properties` / `properties_raw` representations (ids/labels `Properties` / `Properties (raw)`) for file-backed files/folders via existing `set_representation`/persistence (defaults unchanged), showing Path/Kind-Type/Size/Modified with aligned field sets. Pure helper `workspace_shell_dpg/properties.py` (stdlib metadata/type guessing, no file content reads) formats friendly human/local values vs raw bytes/epoch (folder Size `—` in both). Adapter renders properties as read-only wrapped/clipped text; filesystem read-only. Spec/plan `99bc383`; implementation `ce68b49`, `a8f8b71`, `fcab04a`. `./tasks.sh test` → **350 passed** (manual DPG UI smoke not run).

## Completed — Portal placeholder frames (2026-11-13)

- ✅ Portal placeholder frames sub-slice: durable portal `SceneCard` metadata with folder-merge preservation/copy; persistence maps `portals[]` ↔ portal scene cards (load materializes into scene; save always derives/splits portal cards to `portals[]` only, never `cards[]`, drops stale records) with v1/v2 compatibility and `canvas`/`proxies` unchanged. `add_portal` command/menu (“Add portal placeholder”, defaults `portal:<uuid>`, 200×140, “Portal”, stub target, `open_in_place`, `read_only_linked`) via `SceneState`/adapter (select/persist/redraw, `persist_now` scene-derived). Distinct render branch with clipped/wrapped label + target/mode hints (selection-aware) and read-only Inspect (target/mode/mutability); pure hint helper (DPG-free). Out of scope unchanged: navigation/enter/open-in-place projection, proxy resolution/mirroring, mutability enforcement/gates/copy-on-write, cycle guards, target picker. Commits: `de5b1f7`, `c23248d`, `b32cc4e`, `817f44e`, `01dea46`. `./tasks.sh test` → **339 passed** (manual DPG UI smoke not run).

## Completed — Canvas/portal placeholder scaffolding (2026-11-12)

- ✅ Model/persistence-only scaffolding (Approach B): pure `workspace_core.canvas` contracts (`CanvasDocument`, `PortalPlacement`, `ProxyReference`, mode/mutability placeholders, nesting representable with no cycle guards) + v3 shell envelope (`ShellCanvasData`: `canvas`/`scene`/`portals`/`proxies`) with v1/v2 normalization and non-lossy round-trip; always writes v3 while preserving existing v1/v2 card behavior and never resurrecting ephemeral helpers. Adapter load/save threads the envelope so loaded portals/proxies persist unchanged; renderer/behavior unchanged, no portal UI/navigation, no proxy resolution/mirroring, no mutability enforcement/gates, no cycle detection/guards, no copy-on-write, no new Dispatcher commands or portal menu actions. Commits: `c29ac96`, `a75f020`, `81af7b0`, `2008766`. `./tasks.sh test` → **304 passed**.

## Completed — Step 1A: virtual notes add/edit/view-full + resize/reflow (2026-11-11)

- ✅ Add durable virtual notes from canvas menu, edit in DPG multiline popup (`set_note_text`), render wrapped/clipped note text (Pillow layout) with bottom-right resize/reflow (`resize_placement`, min 120×80). Commands view-local/reversible via Dispatcher; atomic `.canvas/shell_canvas.json` persistence. Commits: `ef900de`–`3d62aa8`. `./tasks.sh test` → **284 passed** (manual DPG UI smoke not run).

## Completed — Filesystem cards slice (2026-11-11)

- ✅ Folder listing merged into shell as read-only Path/name cards with saved view overlay + durable virtual notes (`build_folder_scene`, `source_path`, atomic/backward-compatible persistence). Commits: `fafc605`–`e895c9c`. `./tasks.sh test` → **231 passed**.

## Completed — Plan 3 Task 7 (2026-11-11)

- ✅ Verification: `./tasks.sh test` → **216 passed** at that point (all green).
- ✅ Coupling checks: no `node_editor` usage left in `workspace_shell_dpg`; no `dearpygui` import in pure modules.
- ✅ Minimal exports added and covered by public-surface tests: core representation contracts/command factory; shell menu/persistence/defaults helpers.

## Completed — Plan 3 Task 6 (2026-11-11)

- ✅ Tutorial `docs/tutorials/extending-representations.md`: contracts → registry → menu → command dispatch → drawlist view hints → `.canvas` persistence, with a "Task" representation worked example; every API name checked against the implementation.
- ✅ Verified with the brief's `rg` reference check (55 matches) and `./tasks.sh test` → 215 passed.

## Completed — Plan 3 Task 5 (2026-11-10)

- ✅ DPG adapter menu: right-click builds and shows the model-driven context menu (Represent as... + Inspect); submenu choices dispatch set_representation via Dispatcher and persist/redraw on commit.
- ✅ Inspect: read-only info popup rendered in the adapter from card fields.
- ✅ Persistence wiring: startup loads persisted durable canvas (demo + persisted overlay); committed durable changes save atomically to `.canvas/shell_canvas.json`.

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

## Completed — Group-element Task 4 (context menus), drag-out settled (2026-11-07)

- ✅ Context menus landed: element menu (Close Group / Ungroup / Open Group, Leave Group, Open in Tab / Open Container, none for plain boxes), canvas menu (Add Note), right-click hit routing (`_on_right_click` → `_show_element_menu`)
- ✅ Hide/show landed with the context menu work: new groups start open; closing a group hides its members via `Canvas.visible`
- ✅ Task 4 complete: `./tasks.sh test` → 114 passed (commits `09ae821..f02525a`)

## Completed — Group-element Task 5 (container views), no tabs in child windows (2026-11-07)

- ✅ `_open_container` creates a child window + node editor hosting the box's child canvas
- ✅ `_render_container` redraws a hosted child canvas into the container editor
- ✅ `_close_container` destroys the view and marks the box closed
- ✅ Task 5 complete: `./tasks.sh test` → 116 passed (commit `d62a574`)

## Completed — Group-element Task 6 (virtual nodes), take-out / put (2026-11-07)

- ✅ `_create_virtual_node` / `_destroy_virtual_node` build/destroy the DPG
  virtual node (`user_data` → real element id)
- ✅ `_take_out` / `_put` create the bridge's virtual node and record the bridge
- ✅ Task 6 complete: `./tasks.sh test` → 119 passed (commit `84bdad6`)

## Completed — Group-element Task 7 (full suite green and final verification) (2026-11-07)

- ✅ `./tasks.sh test` → **122 passed** end to end; no regressions (after the toolbar add-box group fix `4ebd947`, context-menu wiring, hand-made box action and container positioning fixes; final tree `864904f`).
- ✅ Plan tasks 1–7 all complete; group-element work queue drained to the docs backlog.

## Completed — Post-arc follow-up wave (2026-11-08)

- ✅ Hand-made box GUI entry: toolbar "Add Box (named)" creates a hand-made box via `actions.make_box`; new regression test (`c8073ba`).
- ✅ Open Container review fixes: `_render_container` refresh no longer raises KeyError (hosted editor children cleared before re-add); the child window follows its hosting box on re-open (`cb4800c`); design/plan/state docs synced (`9c90ea4`).
- ✅ "No ability to create group boxes" root-caused: multi-select is Ctrl+Click (Cmd+Click on macOS), not shift-click; MANUAL_TESTS, IMPLEMENTATION_PLAN and spec §7.1 corrected (`06fa301`).
- ✅ Suite: **122 passed** verified fresh in each task.

## Completed — Test hygiene (2026-11-08)

- ✅ Orphan smoke tests moved into the collected tree (`tests/smoke/`, `smoke` marker); the orphan file and `editor/tests/` deleted (`872dae9`).
- ✅ Collecting them exposed the old papered-over segfault: DPG 2.3.1 cannot render without a viewport, so `--headless` is guarded to exit 1 with an explicit error before importing DPG (user decision "Guard it"; RED `--headless exits -11` → GREEN with the guard).
- ✅ Placeholder double-click test replaced by two real behaviour tests of `_handle_global_double_click` (folder box opens a tab; hand-made box toggles open/closed) using the fake-rect seam (DPG rects are zero-sized without a render pass, which segfaults).
- ✅ Source-grep tests on `window.py` strings replaced by real runtime structure tests (toolbar group with three buttons; tab bar hosted in the editor child window; note input reports width=180).
- ✅ Tautological alias-mapping test in `test_actions.py` deleted — real coverage exists in `test_add_box_creates_a_group_box_for_two_selected_notes`.
- ✅ Suite: **124 passed**; every new test mutation-checked to fail (hit-test disabled, toggle swapped, toolbar tag renamed, width zeroed).

## Completed — Container-window arc (2026-11-08)

- ✅ The container view floats as a real `dpg.window`, titled with the box's open-box label (`_open_box_label` shared with `_draw_node`) and themed with the open-box green (`a5067d2`).
- ✅ While the window is open the box leaves its canvas (no duplicate); it returns on close (`74264ee`).
- ✅ Dragging the window writes the position back into the box and persists (via the global `_on_mouse_release` basin; `b72f499`).
- ✅ Closing with the X is reconciled like any close: view dropped, box closed, saved (`a33e2ab`).
- ✅ Right-click on the window frame opens the box's element menu — exactly ["Close Container"] while open (`ea5861a`).
- ✅ Double-click on the frame closes the window back into the box node (`7e160e9`).
- ✅ Suite: **131 passed**; every task RED→GREEN, mutation-checked; MANUAL_TESTS gained six Container Windows scenarios.

## Completed — Sub-plan A: modular node colors/themes (2026-11-08)

- ✅ `editor/themes.py` `apply_node_theme(kind, tag)` builds one theme per kind (`theme-node-<kind>`, fallback folder) and binds the node to it.
- ✅ `editor/window.py` `_draw_node` routes open boxes (`"open-box"`), group-boxes (`"group"`) and regular kinds through the theme builder.
- ✅ Five new behaviour tests (RED→GREEN) in `tests/unit/test_window.py` cover note/file/open-box/group kinds plus redraw re-bind.
- ✅ Suite: **136 passed** (`./tasks.sh test`).

## Completed — Sub-plan B: container window canvas-relative position (2026-11-08)

- ✅ `_get_canvas_scroll()` reads the hosting window's scroll via `_host_window` (DPG scroll queries reject node editors).
- ✅ `_open_container` positions the container window at canvas-relative box pos + scroll (create + refresh branches).
- ✅ `_sync_container_position` writes screen − scroll back as canvas-relative.
- ✅ New tests: scroll default/zero, scroll read, window pos = canvas-relative + scroll, drag end writes canvas-relative back.
- ✅ Task 5: `_on_canvas_scroll` re-anchors open container views to `box + scroll`; registered via `dpg.item_handler_registry` scroll handler in `open_canvas` — open container windows now follow the canvas while it is panned.
- ✅ Suite: **141 passed**.
- ✅ Follow-up (2026-11-08): `_open_container` now redraws after the view is added, so the box leaves the canvas when the container window opens via the element menu (RED→GREEN regression test; suite **142 passed**).

## Backlog (post-group-element)

- **Docs**: MANUAL_TESTS scenarios (context-menu + container-window, incl. hand-made box and container positioning runs) still need a human; decide on root scratch files; add a README.
- **Container-window review leftovers**: whole-branch review of the arc (`8515993..HEAD`) pending.
- **Minor review leftovers (2026-11-08)**: hardcoded box name in GUI add-box actions; duplicated centre computation; stale design §6/§7/§11 open questions.
- **CLI**: `--frames` is now parsed but unused (only headless mode used it — guarded 2026-11-08); consume it with its value or drop the parsing when touching the CLI (P1-5 path validation remains open).
- **Real rendered passes**: rect-based behaviour needs the fake-layout seam; a real render pass requires X (DPG segfaults headless) — keep using the xvfb-style probes from work_logs/2026-11-03 when real layout must be tested.
- **M3**: wire `apply(op)` into canvas writes, or mark it explicitly unstarted.
- **Zoom / infinite pane** (I6), **property inspector** (I4).
- **Inline containers**: render `_render_canvas(child_canvas, container_parent, state, offset=box_pos)` inside a box node, flip `INLINE_CONTAINERS = True`, re-enable container clamping on resize/drag. **Requires a brainstorm before starting.**
- **Issue (later)**: closing a box tab by double-click makes an unrelated node move under the box (to the box's position or the pointer's position). Take up with a proper regression test written from the user's observation first; then fix.

## Later

- Group-box element cross-container relations via virtual nodes (plan Task 6).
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

- Nothing. The group-element design was approved 2026-11-07; Tasks 3–7 completed and the group-element queue drained.
