# PROJECT_STATE.md — Hypergraph Workbench

High-level progress. Updated after every logical change.

## Phase

**Portal open-in-place projection slice (Slice 3, Approach 1) complete on `secondary-main` (2026-11-16, HEAD `73e2243`).** Portals with a set folder-canvas path target can be toggled **Open in place** / **Close projection** from the card context menu. When open, the portal shows a live, read-only embedded view of the target folder canvas inside the frame (folder listing merged with its saved `.canvas`), clipped to the inner content area, with an independent portal-local camera (pan/zoom) persisted in `portal.view_state.projection`. Resize handle wins over inner-content interactions; portal frame/menu remain available and projected items are not interactive (no select/drag/edit inside). Unset/missing/non-directory targets show a clear in-frame status. Implemented via DPG-free `portal_projection` helpers, reversible `set_portal_projection` command/`SceneState` apply, menu toggle, and adapter-side projected scene loading/rendering plus inner input routing/camera persistence; filesystem read-only except `.canvas`. No proxy resolution/mirroring, mutability gates/copy-on-write, cycle guards, or double-click enter. Slice commits: `67241d9` (spec/plan), `ed50cac`, `d863601`, `fb1e307`, `c6937c2`, `8a38b73`, `73e2243`. `./tasks.sh test` → **380 passed**. Manual DPG UI smoke not run (non-interactive environment).

**Portal enter/navigate + breadcrumbs slice complete on `secondary-main` (2026-11-16, HEAD `71797b4`).** Portals with a set path target can be entered from the card context menu (**Enter** intent). The adapter resolves the target relative to the current canvas folder, persists the current canvas before switching, loads the destination folder canvas (`build_folder_scene` + saved `.canvas`), replaces scene/caches/canvas doc/proxies, resets camera and command history for the entered canvas, and maintains a clickable breadcrumb trail for jumping back. Unset/no-target portals and missing/non-directory destinations show a clear message and stay put. Implemented with DPG-free navigation helpers (`resolve_portal_target_folder`, `portal_target_path_value`, `breadcrumb_label`) and adapter-edge UI/state; filesystem read-only except `.canvas`. No proxy resolution/mirroring, mutability gates/copy-on-write, cycle guards, or double-click enter. Implementation commit `71797b4` (plus `5db9ad6` chore removing tracked non-test `.canvas` sidecars per cleanup). `./tasks.sh test` → **360 passed** (manual DPG UI smoke not run).

**Portal set/pick target slice complete on `secondary-main` (2026-11-14, HEAD `700fdc7`).** Portal placeholders can now have a destination set or cleared via the card context menu **“Set target…”** (`edit_portal_target` intent) opening a dialog with a path text field (prefilled from current target) and **Browse** directory picker. Typed paths are treated as relative; browsed absolute selections are converted with `os.path.relpath(..., canvas folder)` so `..` is allowed. Confirming a non-empty trimmed path stores `{"path":"<relative>","kind":"folder_canvas"}`; empty/whitespace clears to stub `{"canvas_id":"stub","kind":"placeholder"}` while preserving other portal fields. Target shown clearly in portal hints and Inspect as the path or “No target”. Implemented as DPG-free helpers/normalization + reversible view-local `set_portal_target` command applied in `SceneState`, with persistence round-trip preserved and no navigation/projection/resolution/validation. Spec/plan `450cb2e`; implementation commits `7493bbe`, `96c4430`, `1ae9832`, `1eaff0f`, `700fdc7`. `./tasks.sh test` → **357 passed** (manual DPG UI smoke not run). Docs: `docs/superpowers/specs/2026-11-14-portal-set-target-design.md`, `docs/superpowers/plans/2026-11-14-portal-set-target.md`.

**Canvas-only saved helper styling complete on `secondary-main` (2026-11-13).** Clarified “ephemeral helper UX” as styling for **canvas-only saved helpers** (not folder files, persisted in `.canvas/`): **virtual notes** and **portal placeholders**. UI-only drawlist styling in `workspace_shell_dpg/adapter_dpg.py` now gives virtual notes a warm/amber frame and portal placeholders a cool teal/blue-green frame (replacing the prior portal palette), each distinct from the other and from unchanged neutral folder-backed/regular cards, with selection highlight kept consistent. No behavior, persistence, command, menu, or content-rendering changes. Spec/plan committed `4588a22`; implementation commit `83c1508` (docs/state recorded in docs commit). `./tasks.sh test` → **350 passed** (manual DPG UI smoke not run). Docs: `docs/superpowers/specs/2026-11-13-canvas-helper-styling-design.md`, `docs/superpowers/plans/2026-11-13-canvas-helper-styling.md`.

**Properties/attributes representation complete (read-only) on `secondary-main` (2026-11-13).** File-backed files/folders can be shown as `properties` or `properties_raw` (ids/labels `Properties` / `Properties (raw)`) via existing `set_representation`/persistence (defaults unchanged), displaying Path/Kind-Type/Size/Modified with aligned field sets. Friendly mode uses human/local formatting (human-readable size, local mtime, simplified kind/type) while raw mode shows explicit bytes/epoch/`—` for folder size in both modes. Implemented as a pure helper `workspace_shell_dpg/properties.py` (stdlib metadata/type guessing, no file content reads, no extra deps) with adapter text rendering; filesystem remains read-only. Spec/plan committed `99bc383`; implementation commits `ce68b49`, `a8f8b71`, `fcab04a` (docs/state recorded in this task’s commit). `./tasks.sh test` → **350 passed** (manual DPG UI smoke not run). Docs: `docs/superpowers/specs/2026-11-14-properties-representation-design.md`, `docs/superpowers/plans/2026-11-14-properties-representation.md`.

**Portal placeholder frames complete on `secondary-main` (2026-11-13, HEAD `01dea46`).** Portal cards are durable scene objects that render as distinct placeholder frames (selection-aware, with clipped/wrapped label plus target/mode hints) and support select/move/resize plus create via the “Add portal placeholder” menu/`add_portal` command (defaults: `portal:<uuid>`, 200×140, label “Portal”, stub `target_id`, mode `open_in_place`, mutability `read_only_linked`). Portal metadata lives on `SceneCard` with folder-merge preservation/copy; persistence materializes `portals[]` into scene cards on load and always derives/splits portal cards to `portals[]` on save (never `cards[]`, scene-derived so stale records are dropped), preserving v1/v2 compatibility and leaving `canvas`/`proxies` unchanged. Inspect shows read-only portal target/mode/mutability. Out of scope unchanged: no navigation/enter/open-in-place projection, no proxy resolution/mirroring, no mutability enforcement/gates/copy-on-write, no cycle guards, no target picker. Filesystem read-only except `.canvas`; DPG adapter-only; no `node_editor` in `workspace_shell_dpg`. Commits: `de5b1f7`, `c23248d`, `b32cc4e`, `817f44e`, `01dea46`. Full suite: **339 passed** (manual DPG UI smoke not run). Docs: `docs/superpowers/specs/2026-11-13-portal-placeholder-frames-design.md`, `docs/superpowers/plans/2026-11-13-portal-placeholder-frames.md`.

**Image display representation complete on `secondary-main` (2026-11-12, HEAD `42da7af`).** Read-only `image` representation (id `image`, label "Image", `IMAGE_SPEC`) registered for image-candidate file-backed files and selectable via existing `set_representation`/persistence (defaults unchanged). Pure `workspace_shell_dpg.image_preview` handles detection and Pillow decode (raster **png, jpg/jpeg, gif, webp, bmp**; animated GIF as static first frame) plus SVG best-effort rendering when a supported renderer is available, cover/fill UVs (aspect-preserving crop), and clear in-card fallback lines for unavailable/unreadable/unsupported/decode-failed/SVG-no-renderer cases. Adapter keeps a session image cache keyed by `(resolved_path_str, mtime_ns, size)`, renders via `draw_image` with cover UVs, recomputes UVs/draw rect on resize/zoom without re-decode, and replaces/deletes superseded textures (session scope). Filesystem read-only; decoded pixels/textures never persisted; no new Dispatcher commands. Commits: `1abc18a`, `bb85332`, `f0c82b0`, `42da7af`. Full suite: **318 passed** (manual DPG UI smoke not run). Docs: `docs/superpowers/specs/2026-11-12-image-display-design.md`, `docs/superpowers/plans/2026-11-12-image-display-representation.md`.

**Canvas/portal placeholder scaffolding complete on `secondary-main` (2026-11-12, HEAD `2008766`).** Model/persistence-only nested canvas/portal scaffolding (Approach B): pure `workspace_core.canvas` contracts (`CanvasDocument`, `PortalPlacement`, `ProxyReference`, mode/mutability placeholders, nesting representable with no guards) and a v3 shell-persistence envelope (`ShellCanvasData`: `canvas`/`scene`/`portals`/`proxies`) with v1/v2 normalization and non-lossy v3 round-trip. `load_shell_canvas`/`save_shell_canvas` always write v3, preserve existing durable card behavior, and never resurrect ephemeral helpers; the adapter threads the envelope through load/save so loaded portals/proxies persist unchanged. No portal rendering/navigation, no proxy resolution/mirroring, no mutability enforcement/gates, no cycle detection/guards, no copy-on-write, and no new Dispatcher commands or portal UI/menu actions; renderer/draw path and filesystem behavior unchanged. Commits: `c29ac96`, `a75f020`, `81af7b0`, `2008766`. Full suite: **304 passed** (manual DPG UI smoke not run). Docs: `docs/superpowers/specs/2026-11-12-canvas-portal-scaffolding-design.md`, `docs/superpowers/plans/2026-11-12-canvas-portal-scaffolding.md`.

**MIME-aware Preview representation slice complete on `secondary-main` (2026-11-11, HEAD `dd03ef8`).** Read-only `preview` representation (id `preview`, label `Preview`) registered for file-backed file/folder cards in `workspace_shell_dpg` and selectable via Represent as…. Pure helper `workspace_shell_dpg.preview` (`preview_lines_for_card`, `cached_preview_lines_for_card`, `preview_cache_key`) uses stdlib `mimetypes` plus a small texty-application set and a no-NUL UTF-8 sniff for unknown MIME, decodes UTF-8 with `errors="replace"`, and caps at 16 KB or 200 lines (whichever first) appending `… (truncated)` when cut; folders/non-text/unreadable cases return clear fallbacks. Adapter renders preview cards wrapped/clipped with a session cache keyed by `(path, mtime_ns, size, 16384, 200)`. Filesystem remains read-only and preview content is never persisted to `.canvas`. Commits: `29134f3`, `be596ca`, `dd03ef8`. Full suite: **296 passed** (manual DPG UI smoke not run). Docs: `docs/superpowers/specs/2026-11-11-mime-preview-design.md`, `docs/superpowers/plans/2026-11-11-mime-preview.md`.

**Step 1A (Plan 3) — virtual notes add/edit/view-full + resize/reflow complete on `secondary-main` (2026-11-11, HEAD `3d62aa8`).** Built on the filesystem-cards shell: users can add durable virtual notes from right-click empty canvas, edit text in an in-app DPG multiline popup (Save dispatches `set_note_text`), view wrapped/clipped note text on cards, and resize via bottom-right handle (min 120×80, reflow via Pillow). Committed view-local changes (`add_note`, `set_note_text`, `resize_placement`, plus move/set-representation) go through `workspace_core.Dispatcher`/`SceneState`, persist atomically in `.canvas/shell_canvas.json`; transient previews stay outside commands. Pure modules DPG-free; no `node_editor`. Commits: `ef900de`, `f69d3fe`, `c600a06`, `9a1d1d8`, `375fc3f`, `558756d`, `9607cbb`, `3962e52`, `045247f`, `3d62aa8`. Full suite: **284 passed** (manual DPG UI smoke not run). Handoffs: `docs/HANDOFF_2026-11-11-filesystem-cards.md`, `docs/superpowers/specs/2026-11-11-plan-3-notes-edit-resize-design.md`.

**Filesystem cards slice complete on `secondary-main` (2026-11-11, HEAD `e895c9c`).** The drawlist shell lists an opened folder’s direct file/folder entries as read-only **Path/name** cards merged with saved view state and durable virtual notes; file-backed view state persists alongside durable notes (atomic, backward-compatible). Commits: `fafc605`–`e895c9c`. Full suite at that point: **231 passed**.

**Plan 3 Task 7 complete (2026-11-11).** Verification, minimal exports, and handoff for the representation foundation: `./tasks.sh test` → **216 passed** at that point; representation contracts/registry, menu/Inspect wiring, durable virtual-note persistence, tutorial and exports in place. Task 7 commit: `chore(plan-3): finalize representation foundation verification`.

**Plan 3 Task 6 complete (2026-11-11).** The extension tutorial `docs/tutorials/extending-representations.md` documents how to add a representation to the drawlist shell: define a `RepresentationSpec`, register it in the `RepresentationRegistry`, map actions/menu items to `workspace_core` commands dispatched via `Dispatcher`, reflect `view_kind`/`content_hint` in the drawlist, and persist durable state in `.canvas` (ephemeral helpers excluded). Fallback and Virtual note are the worked example; a "Task" representation walks the whole path end to end. Every claim was checked against the implemented APIs. Suite: **215 passed**.

**Plan 3 Task 5 complete (2026-11-10).** The DPG adapter shell is now wired to the representation foundation: right-click opens a popup context menu rendered from the pure menu model (Represent as... submenu + Inspect), Inspect is a read-only info popup in the adapter, startup loads the persisted durable canvas via `initial_scene` (demo + persisted overlay), and committed durable changes persist via the atomic `.canvas/shell_canvas.json` save. Suite: **211 passed**. Manual smoke limited (DPG interaction not automatable here).

**Tab-first implementation complete (2026-11-06).** 88 tests green; headless startup exits 0. Each folder box now opens in its own tab showing its **child canvas**; the tab renderer and `visible(include_children=...)` are reusable building blocks for the later inline-container version. P0 duplicate-tab crash fixed; tab-close lifecycle reconciled via `owner_canvas`/`box_id`. Step-by-step review: `CODE_REVIEW_2026-11-06.md`. **Open decision: inline containers — deferred pending a brainstorm.** After that: wire `apply(op)` into canvas writes (M3).

**Group-element Task 1/2 complete (2026-11-07).** A second review of the tab-first commit plus the then-uncommitted group work returned "with fixes"; all eight Important findings are fixed and the tree is split into per-task commits (`cfe8844`, `f4b0fda`, `f6a744a`, `a66dd37`). Group-box model helpers, guarded group actions with directional `{"container", "direction"}` bridges, and the window group-branch fix are in. 100 tests green; every commit snapshot re-verified isolated. Task 3 remainder (members follow dragged frame, clamping, `open_container` rejecting groups) was then completed and is recorded below.

**Group-element Task 3 complete (2026-11-07, `c110d29`+`8678a22`).** Design approved (self-stamp kept; `container_canvas` quiet). Dragging a group frame now carries its members; member drags clamp to the group rect (membership beats the open-box branch after the review fix); `open_container` rejects group-boxes; review wave fixed and pinned the rest. 107→108 tests green. **Drag-out settled by the user:** clamp stays absolute; `actions.leave_group` (one member exits, group survives) is the explicit exit, with a Leave Group context-menu item committed into Task 4's scope (spec deviation 4).

**Group-element Task 4 complete (2026-11-07, `f02525a`).** Context menus landed: `_on_right_click` hit-tests and routes to `_show_element_menu` (element menu) or the canvas menu; `_element_menu_items` maps shape to entries (Close Group/Ungroup/Open Group, Leave Group, Open in Tab, none for plain boxes). Hide/show landed with it: new groups start open, `visible()` hides closed-group members. Suite: **114 passed** (`./tasks.sh test`). **Task 5 complete (2026-11-07, `d62a574`):** container views landed as child window + node editor (`_open_container`/`_render_container`/`_close_container`), no tabs in child windows; suite: **116 passed**. **Task 6 complete (2026-11-07, `84bdad6`).** Virtual nodes landed: `_create_virtual_node`/`_destroy_virtual_node` build/destroy the DPG node bridged to a real element via `user_data`; `_take_out`/`_put` create the bridge's virtual node and record the bridge. Suite: **119 passed**. **Task 7 complete (2026-11-07):** full suite green at **120 passed** (after the toolbar add-box group fix `4ebd947`); group-element plan tasks 1–7 all complete; queue drained to the post-group docs/CLI/M3 backlog. Post-arc fix wave (context-menu wiring `802d649`, hand-made box action `c8073ba`, container positioning `814c147`) ended the arc at **122 passed** (final tree `864904f`).

**Post-arc follow-up wave (2026-11-08).** Hand-made-box GUI entry landed (toolbar "Add Box (named)" via `_on_add_box_members`, `c8073ba`); a dispatched review found the container-view refresh path broken and it now re-renders without KeyError, with the child window following its hosting box on re-open (`cb4800c`, docs sync `9c90ea4`); the "no ability to create group boxes" report was root-caused to stale shift-click instructions — multi-select is Ctrl+Click / Cmd+Click, docs corrected (`06fa301`). Suite steady at **122 passed**.

**Container-window arc complete (2026-11-08).** The locked `Open Container` child panel is replaced by a floating window that **IS** the box — one element, several representations ("shown as container window" is GUI state in `_CONTAINER_VIEWS`; no model change). The window carries the box's open-box label and green theme, is movable/resizable/closable, opens at the box's stored position, and its position writes back on drag end and persists. While open, the box vanishes from its canvas (no duplicate); X-close is reconciled like any close; the frame answers right-click ("Close Container") and double-click (closes into the box node). Design `docs/superpowers/specs/2026-11-08-container-window-design.md`, plan Tasks 1–7 each RED→GREEN. Suite: **131 passed**. Remaining: MANUAL_TESTS human run, whole-branch review.

**Sub-plan A complete (2026-11-08).** The colors never reached the renderer: `editor/window.py` kept hardcoded `_apply_open_box_theme` / `_apply_default_node_theme` and `_draw_node` branched only on `is_open_box`, so regular nodes were bound to a colour-less shared default theme. Fixed by routing `_draw_node` through `editor.themes.apply_node_theme(kind, tag)` (open boxes → `"open-box"`, group-boxes → `"group"`, everything else → its own kind). Five new behaviour tests (RED→GREEN) assert the drawn node binds to its kind theme and that redraws re-bind. Suite: **136 passed**. Design `2026-11-08-entity-representations.md` sub-plan A marked completed.

**Sub-plan B complete (2026-11-08).** The container window now positions canvas-relative: `_get_canvas_scroll()` reads the hosting window's scroll, `_open_container` sets window pos = box pos + scroll (create + refresh), `_sync_container_position` writes screen − scroll back as canvas coords, and Task 5 added `_on_canvas_scroll` + scroll-handler registration so open container windows follow the canvas while it is panned. DPG scroll queries reject node editors, so the scroll owner is the hosting window (`_host_window`); scroll handlers need an ItemHandlerRegistry parent. Suite: **141 passed**. Follow-up fix (menu-open redraw) → suite **142 passed**. Design sub-plan B marked completed.

- **Test hygiene complete (2026-11-08).** The orphan smoke tests are gone from `editor/tests` and now live collected in `tests/smoke/` (marker registered); collecting them exposed the known-but-papered-over segfault: DearPyGUI 2.3.1 cannot render without a viewport, so `--headless --frames N` now exits 1 with an explicit error (user decision "Guard it"). The pass-only placeholder, the two source-grep tests and the tautological alias test are replaced by real behaviour tests (double-click hit-test, toolbar structure, note input width), each mutation-checked.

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
- [x] Box tab creation fix (2026-11-06): tab attached with `parent="tab_bar"`, per-tab node tags (`ab902a5`)
- [x] Draw-resource leak fixed: shared themes and one resize registry (`6c416c1`)
- [x] Nested open-box offsets accumulate the full container chain (`6c416c1`)
- [x] Tab-close reconciliation: closed tabs drop state and close their boxes (`6fa100a`)
- [x] Merged `m2-editor-polish` into `main`; step-by-step review written (`c478ef8`, `CODE_REVIEW_2026-11-06.md`)
- [x] Group-element Task 1 done (2026-11-07): `is_group_box`, `group_members`, `container_canvas` helpers (`cfe8844`)
- [x] Group-element Task 2 done (2026-11-07): guarded group actions with directional bridges (`f4b0fda`)
- [x] Window group-branch fix + duplicate-test removal (2026-11-07, `f6a744a`)
- [x] Review-fix round: all eight Important review findings fixed; deviations ratified in the plan doc (`a66dd37`)
- [x] Hand-made box GUI entry done (2026-11-08): `_on_add_box_members`, toolbar "Add Box (named)" + regression test (`c8073ba`)
- [x] Container-view refresh fix done (2026-11-08): hosted views re-render without KeyError; child window follows its box on re-open (`cb4800c`, docs sync `9c90ea4`)
- [x] Multi-select docs corrected (2026-11-08): group creation is Ctrl+Click / Cmd+Click, not shift-click (`06fa301`)
- [x] Test hygiene done (2026-11-08): smoke tests collected and guarded (`872dae9`); placeholder/tautology/source-grep tests replaced with behaviour tests (`a527135`)
- [x] Container-window arc done (2026-11-08): the container view floats as a titled, themed, movable window that IS the box (label `a5067d2`), the box leaves its canvas while open (`74264ee`), drags write the position back and persist (`b72f499`), X-close reconciles (`a33e2ab`), right-click offers Close Container (`ea5861a`), double-click closes (`7e160e9`); 131 passed

## Branches (2026-11-08)

| Branch | Owner | Purpose | Head |
|--------|-------|---------|------|
| `main` | shared | integration; container-window arc complete | `7e160e9` |
| `m2-canvas` | user (their copy) | frozen for the manual Gherkin pass | `46c9108` |
| `m1-model` | agent worktree | model worktree | `ce879a5` |
| `m2-editor-polish` | — | merged into `main`, deleted locally 2026-11-06 | — |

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
| Keep `m2-canvas` as-is (option 3) | 2026-10-30 | user choice |
| Group-box self-stamp (`box["group_id"]` = own id) is kept | 2026-11-07 | user (spec approval) |
| `container_canvas` is the quiet face: unknown ids and non-boxes return `None`; `child_canvas` stays strict | 2026-11-07 | user (spec approval) |
| Group-element & container design (`2026-11-06-group-box-container-design.md`) **approved**; Tasks 3–6 may proceed | 2026-11-07 | user |

## Open (2026-11-08)

- **Spec approval:** `2026-11-06-group-box-container-design.md` **approved 2026-11-07** (self-stamp kept; `container_canvas` quiet; document approved). Unblocked: Tasks 3–6.
- **Group-element arc complete:** Tasks 1–7 all landed (Tasks 3–6 implemented per plan; Task 7 suite green at 120 passed, 2026-11-07). The second code review's Critical C1 (toolbar add-box never created a group-box) was fixed in `4ebd947` with a RED→GREEN test; Critical C2 (spec §8/§9 status drift) was synced; post-arc fixes (context-menu wiring, hand-made box action, container positioning and refresh) ended the arc at **122 passed** (`864904f`).
- `merge.apply()` is still not wired into canvas writes; no conflict detection (M3).
- CLI `--frames N` can be mistaken for the folder; paths are not validated.
- Test hygiene resolved (2026-11-08): the orphan smoke test, the pass-only placeholder, the tautological alias test and the two source-grep tests are replaced or removed; the smoke tier runs collected and `--headless` fails cleanly (`872dae9`, `a527135`).
- Docs: `MANUAL_TESTS.md` gained context-menu and container-window Gherkin scenarios (unchecked until run by a human; container scenarios need at least one hand-made box for the positioning scenario); no README.
- Container-window arc complete (2026-11-08, Tasks 1–6 + docs): whole-branch review still pending.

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