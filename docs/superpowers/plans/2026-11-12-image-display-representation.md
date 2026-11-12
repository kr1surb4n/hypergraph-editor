# Image Display Representation (Read-Only) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a read-only “Image display” representation for file-backed image files that renders a cover-filled, aspect-preserving image in-card (with session texture cache and clear fallbacks), selectable via “Represent as…” and persisted as view state.

**Architecture:** Implement a pure DPG-free helper module (`workspace_shell_dpg.image_preview`) for image-candidate detection, Pillow-based decode (static first frame for GIF), best-effort SVG rasterization, cover-fit UV calculation, and fallback messages. Register `IMAGE_SPEC` for applicable file-backed files in `representation_defaults`. In `adapter_dpg.py`, load/cache textures by file version and draw `dpg.draw_image` with computed cover UVs (resize/zoom recompute UVs only), falling back to in-card text on errors. No new Dispatcher commands; filesystem remains read-only.

**Tech Stack:** Python 3.13, pytest, Pillow (existing dep), DearPyGUI 2.x adapter edge only (`dpg.add_texture_registry`/`add_static_texture`/`draw_image`), `workspace_core` representation contracts.

**Spec:** `docs/superpowers/specs/2026-11-12-image-display-design.md`

## Global Constraints

- **Read-only:** filesystem remains read-only; never write/modify source files and never persist decoded pixels/textures. Only view state (`representation_id`) persists via existing paths.
- **Boundaries:** pure modules (`workspace_core`, and `workspace_shell_dpg` helpers including the new image helper) must not import `dearpygui`. No `node_editor` APIs in `workspace_shell_dpg`.
- **Formats/behavior:** raster **png, jpg/jpeg, gif, webp, bmp** rendered as images; **animated GIF shows static first frame**. **SVG is best-effort** (render if a supported renderer is available; otherwise clear in-card fallback). **Fit:** cover/fill preserving aspect ratio (crop) and reflow on resize/zoom. Unavailable/unreadable/unsupported/decode-failed/SVG-no-renderer → clear in-card fallback message, remain in Image representation.
- **Caching/perf:** adapter session cache keyed by `(resolved_path_str, mtime_ns, file_size)`; re-decode/re-upload only on file version change, recompute UVs/draw rect on resize/zoom. Replace/delete superseded textures to avoid leaks (session scope acceptable).
- **Commands/state:** no new `Dispatcher` commands; selecting representation uses existing `set_representation` and persistence flow. Context defaults unchanged.
- **Comments & style:** plain-English comment above every function and above non-obvious logical steps; keep accurate. Conventional commits. Run `./tasks.sh test` before finishing.

## Review Focus

- **SVG best-effort without required renderer:** SVG candidate must render if a supported renderer is available, but when no renderer is available or rasterization fails it must produce a clear fallback result/message (no crash) — tests must not require external SVG deps. → Task 1 tests `test_decode_svg_without_renderer_returns_fallback` (and/or equivalent unavailable-path test) and fallback-message coverage.
- **Cover-fit cropping correctness:** UVs/region must preserve aspect ratio and fill the target (crop centered) across wider/taller/exact-fit cases, and guard degenerate sizes safely. → Task 1 tests `test_cover_uv_wider_image_crops_horizontally`, `test_cover_uv_taller_image_crops_vertically`, `test_cover_uv_degenerate_returns_safe_result`.
- **Animated GIF/static first frame & raster decode:** GIF (and other rasters) must decode to RGBA with correct dimensions using the first frame only; decode failures/unreadable/unsupported must not crash. → Task 1 tests `test_decode_gif_uses_first_frame`, `test_decode_missing_or_unreadable_returns_fallback`, `test_decode_unsupported_or_corrupt_returns_fallback`.
- **Texture cache invalidation & no re-decode on resize:** adapter must key by `(path, mtime_ns, size)` so changed files reload and unchanged files reuse texture; resize/zoom must not trigger re-decode (UV/draw rect only). → Task 3 implementation/tests/checks for cache-key usage and render path (and manual smoke note).
- **Applicability/registry separation:** Image spec offered for image-candidate file-backed files (not folders/non-candidates) and selection persists via existing `set_representation`; non-image cards/render behavior unchanged. → Task 2 tests for `IMAGE_SPEC` applicability/menu/dispatch and regression expectations.

---

## File Structure

- **Create (pure, DPG-free):** `hypergraph-easy-library/src/workspace_shell_dpg/image_preview.py` — detection, raster/SVG-best-effort decode to RGBA, cover UV math, fallback messages/helpers.
- **Create (tests):** `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_image_preview.py` — unit tests for detection, decode (Pillow fixtures), SVG unavailable fallback, cover UVs, failures.
- **Modify:** `hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py` — add/register `IMAGE_SPEC` (id/label/applicability) without changing defaults.
- **Modify (tests):** `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py` and/or `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_menu.py` — assert Image appears for applicable files, not for folders/non-candidates, and dispatch/persist selection.
- **Modify (DPG edge):** `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py` — image session cache, texture registry/tag management, render branch for `image` with cover UVs and fallback text; thread cache through state/render/redraw.
- **Modify (docs/state):** `PROJECT_STATE.md`, `NEXT_STEPS.md`, and create `work_logs/YYYY-MM-DD_HH-MM_image-display-representation.md` (Task 4).

## Interfaces & conventions

- **Image representation:** `IMAGE_SPEC` with `id="image"`, `label="Image"` (or consistent label), `view_kind="image"` (or consistent), `content_hint="source_path"`, `is_fallback=False`, priority aligned with other file representations; applicable to file-backed files that are image candidates. Registered in `default_registry()`; defaults unchanged.
- **Pure helper (proposed, exact names/types fixed here):**
  - `IMAGE_EXTENSIONS: set[str]` (lowercase, e.g. `{".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg"}`).
  - `is_image_candidate(source_path: str | None, kind: str | None = None) -> bool` — `True` for file-backed file candidates by suffix/extension (and/or MIME) for supported raster types and `.svg`; `False` for folders/missing/non-candidates.
  - `decode_image_for_card(folder: Path | str, source_path: str | None, kind: str) -> tuple[list[float] | None, int | None, int | None, str | None]` returning `(rgba_flat_0_1, width, height, error_reason_or_None)`; on success `rgba_flat_0_1` is a flat list of floats in `[0,1]` length `width*height*4` (RGBA) and reason is `None`; on failure pixels/size are `None` and reason is a short message (e.g. `"Cannot read file"`, `"Unsupported image format"`, `"Decode error"`, `"SVG renderer unavailable"`). Raster decoded via Pillow RGBA, animated/multi-frame uses **first frame**. SVG best-effort: attempt available renderer; if unavailable/fails return fallback reason (no crash). Never raises for bad/missing input.
  - `cover_uv(image_w: int, image_h: int, target_w: float | int, target_h: float | int) -> tuple[float, float, float, float] | None` returning `(u0,v0,u1,v1)` for cover/crop preserving aspect ratio, or `None` for degenerate inputs.
  - `image_fallback_lines(reason: str | None = None) -> list[str]` returning clear in-card fallback lines (e.g. header + reason).
- **Adapter:** session cache `state["image_cache"]` (dict) keyed by `(resolved_path_str, mtime_ns, file_size)` storing at least `{"tag": str, "w": int, "h": int}` for uploaded textures; a texture registry tag (e.g. `"image_texture_registry"`) and unique texture tags per cached image. Use `dpg.add_texture_registry`/`dpg.add_static_texture(width, height, default_value=<flat rgba floats>, parent=<registry>)` and `dpg.draw_image(texture_tag, pmin=(x1,y1), pmax=(x2,y2), uv_min=(u0,v0), uv_max=(u1,v1), parent=drawlist)` (DPG 2.x). Delete/replace superseded textures when file version changes.

---

### Task 1: Pure image helper — detection, decode, cover UVs, fallbacks

**Files:**
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/image_preview.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_image_preview.py`

**Interfaces (produces):**
- `IMAGE_EXTENSIONS` set and `is_image_candidate(source_path, kind=None) -> bool`.
- `decode_image_for_card(folder, source_path, kind) -> (rgba_flat_0_1|None, w|None, h|None, reason|None)` (Pillow raster, first frame for GIF; SVG best-effort renderer if available else fallback reason; never raises).
- `cover_uv(image_w, image_h, target_w, target_h) -> (u0,v0,u1,v1)|None` (cover/crop, center).
- `image_fallback_lines(reason=None) -> list[str]`.

- [ ] **Step 1: Write failing tests**

Create `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_image_preview.py` (use `tmp_path`, create images with Pillow `Image.new/save`):
- `test_is_image_candidate_for_supported_raster_and_svg()` — `is_image_candidate("a.png","file")`, `("a.JPG","file")`, `("a.gif","file")`, `("a.webp","file")`, `("a.bmp","file")`, `("a.svg","file")` are `True`; `("a.txt","file")`, `("a","file")`, `("dir.png","folder")`, `(None,"file")` are `False`.
- `test_decode_png_returns_rgba_and_dimensions(tmp_path)` — save small RGBA PNG, decode returns flat floats len `w*h*4` with correct `w,h` and `reason is None`.
- `test_decode_gif_uses_first_frame(tmp_path)` — create multi-frame GIF (or GIF with distinct first frame) and assert decoded pixels/dimensions correspond to first frame.
- `test_decode_missing_or_unreadable_returns_fallback(tmp_path)` — missing path returns `(None,None,None,<reason>)` with clear reason (e.g. contains “Cannot read” or similar non-crashing).
- `test_decode_unsupported_or_corrupt_returns_fallback(tmp_path)` — write corrupt/non-image bytes with `.png` extension returns fallback (no raise).
- `test_decode_svg_without_renderer_returns_fallback(tmp_path)` — write minimal `.svg` file; if no SVG renderer available in environment result must be fallback with unavailable/unsupported reason (test must pass regardless of installed renderers; assert no crash and reason is not None on failure path). If a renderer happens to be available, accept a successful decode (rgba, w>0, h>0) as valid.
- `test_cover_uv_wider_image_crops_horizontally()` — image 200x100 into target 100x100 => vertical full (v0=0,v1=1), horizontal centered crop (u0>0,u1<1).
- `test_cover_uv_taller_image_crops_vertically()` — image 100x200 into target 100x100 => horizontal full, vertical cropped.
- `test_cover_uv_degenerate_returns_safe_result()` — zero/negative dims return `None`.
- `test_image_fallback_lines_includes_reason()` — returns non-empty lines including reason text.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_image_preview.py -v`  
Expected: FAIL (module/functions missing).

- [ ] **Step 3: Implement `image_preview.py`**

Create pure module (no `dearpygui`). Implement:
- detection via lowercase suffix (and optional MIME) for `IMAGE_EXTENSIONS`, file kind only.
- `decode_image_for_card`: resolve path, handle folder/non-file/missing; for `.svg` try best-effort rasterization (e.g. attempt `cairosvg.svg2png` to bytes then open with Pillow if available, else return `("SVG renderer unavailable")` reason) without hard dependency; for raster use `Image.open`, `seek(0)`/first frame for multi-frame GIF, convert to `RGBA`, flatten pixels to list of floats in `[0,1]`; catch `OSError`/`Image.DecompressionBombError`/decode errors and return fallback reason; never raise.
- `cover_uv`: compute scale `max(tw/iw, th/ih)`, scaled size, centered crop to target, map to UVs `[0,1]`; return `None` for degenerate.
- `image_fallback_lines`: e.g. `["Cannot display image"] + ([reason] if reason else [])`.
Add plain-English comments above every function and non-obvious steps.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_image_preview.py -v`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/image_preview.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_image_preview.py
git commit -m "feat(shell): add pure image decode and cover-fit helpers"
```

---

### Task 2: Register Image representation and menu applicability

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py`
- Modify: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py`
- Modify (if needed): `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_menu.py`

**Interfaces (produces):**
- `IMAGE_SPEC = RepresentationSpec(id="image", label="Image", applicable=<image-candidate file-backed file>, priority=10, is_fallback=False, view_kind="image", content_hint="source_path")` registered in `default_registry()`. Defaults unchanged.
- “Represent as…” for applicable image file cards includes “Image” and dispatches `set_representation` to `image`; not offered for folders or non-image files.

- [ ] **Step 1: Write failing tests**

In `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py` add (following existing patterns/helpers):
- `test_represent_as_menu_offers_image_for_image_file_card()` — file-backed file card with `source_path="photo.png"`, `kind="file"` has “Image” in “Represent as…” submenu and selecting it dispatches `set_representation` payload `{"placement_id": ..., "representation_id": "image"}` via `Dispatcher`/`SceneState`.
- `test_represent_as_menu_offers_image_for_svg_file_card()` — `source_path="icon.svg"` offers “Image”.
- `test_represent_as_menu_does_not_offer_image_for_folder_or_non_image()` — folder card and file-backed non-image (e.g. `notes.txt`) do not offer “Image”.
- `test_default_registry_resolves_file_cards_to_path_name_not_image()` — default for image file card remains `path_name` (defaults unchanged).

Adjust any existing menu-order assertions only if necessary to include the new applicable spec while keeping defaults/behavior correct.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_menu.py -v`  
Expected: FAIL (Image missing / behavior mismatch).

- [ ] **Step 3: Implement `IMAGE_SPEC` registration**

In `representation_defaults.py`, import and use `is_image_candidate` from `workspace_shell_dpg.image_preview` (or implement equivalent pure predicate consistent with it). Add predicate `_applies_to_image_files` (file-backed file, image candidate). Define `IMAGE_SPEC` (id `image`, label `Image`, `view_kind="image"`, `content_hint="source_path"`, `priority=10`) and register it in `default_registry()` without changing `set_context_default` calls.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_menu.py -v`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_menu.py
git commit -m "feat(shell): register image display representation"
```

---

### Task 3: Adapter image rendering with texture cache and cover UVs

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py`

**Interfaces (consumes/produces):**
- Consumes Task 1 helpers: `decode_image_for_card`, `cover_uv`, `image_fallback_lines`.
- Produces render support for `card.representation_id == "image"`: session cache keyed by `(resolved_path_str, mtime_ns, size)` mapping to uploaded texture tag and image dims; DPG texture registry management; draw via `dpg.draw_image` with cover UVs (resize/zoom recompute UVs/draw rect only, no re-decode on resize); clear in-card fallback text on failure/unavailable. Non-image rendering unchanged.

- [ ] **Step 1: Add state/cache and texture registry setup**

In `adapter_dpg.py`:
- Import `decode_image_for_card`, `cover_uv`, `image_fallback_lines` from `workspace_shell_dpg.image_preview`.
- In `main()`, create a texture registry (e.g. `dpg.add_texture_registry(tag="image_texture_registry")`) and initialize `state["image_cache"] = {}`. Thread `state["image_cache"]` through `redraw()` into `render(...)` (extend `render` signature with `image_cache: dict | None = None`, default `None`, to avoid breaking existing callers).

- [ ] **Step 2: Implement cached texture load/update helper(s) in adapter**

Add adapter-local helper(s) (with plain-English comments) to:
- build cache key `(resolved_path_str, mtime_ns, size)` via `stat` (invalidate on change; handle `OSError` by returning fallback path);
- on miss/change, delete previous texture tag if present (`dpg.delete_item(tag)` when exists), call `decode_image_for_card`, and if successful create a unique texture tag and `dpg.add_static_texture(width, height, default_value=rgba_flat_0_1, parent="image_texture_registry", tag=tag)` then cache `{ "tag": tag, "w": w, "h": h }`;
- on decode failure, remove stale texture/cache entry for that key/path as appropriate and return failure reason for fallback rendering.

- [ ] **Step 3: Implement image render branch with cover UVs and fallback**

In `render(...)`, for cards where `card.representation_id == "image"` and `folder`/`image_cache` available:
- resolve file version and obtain cached texture+dims or failure reason;
- on success and valid target rect, compute `cover_uv(iw, ih, target_w_px, target_h_px)` using current draw rect pixel size; if UVs valid draw `dpg.draw_image(tag, (x1,y1), (x2,y2), uv_min=(u0,v0), uv_max=(u1,v1), parent=drawlist)`; on degenerate/None UV fall back to message;
- on failure, draw `image_fallback_lines(reason)` as wrapped/clipped in-card text (reuse existing note/preview text layout approach or simple `layout_note_text`/`draw_text` consistent with card metrics) without crashing.
- Keep existing `preview`, note, and default label branches unchanged.

- [ ] **Step 4: Run focused and related tests**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_image_preview.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py -v`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py
git commit -m "feat(shell): render image representation with cached textures"
```

---

### Task 4: Verification, docs/state alignment, and cleanup

**Files:**
- Modify: `PROJECT_STATE.md`, `NEXT_STEPS.md`
- Create: `work_logs/YYYY-MM-DD_HH-MM_image-display-representation.md`
- Modify (only if needed): `hypergraph-easy-library/src/workspace_shell_dpg/README.md`

- [ ] **Step 1: Run full verification and coupling checks**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && ./tasks.sh test`  
Expected: PASS (all tests green).

Run:
```bash
cd /home/kris/00___Castle/07__WorkShops/hypergraph && \
rg -n "import dearpygui|from dearpygui" hypergraph-easy-library/src/workspace_core hypergraph-easy-library/src/workspace_shell_dpg/image_preview.py hypergraph-easy-library/src/workspace_shell_dpg/preview.py hypergraph-easy-library/src/workspace_shell_dpg/scene.py hypergraph-easy-library/src/workspace_shell_dpg/persistence.py hypergraph-easy-library/src/workspace_shell_dpg/folder_scene.py hypergraph-easy-library/src/workspace_shell_dpg/canvas_state.py hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py 2>&1; echo "---"; \
rg -n "node_editor" hypergraph-easy-library/src/workspace_shell_dpg 2>&1
```
Expected: no matches.

- [ ] **Step 2: Update docs/state/log**

- Update `PROJECT_STATE.md` and `NEXT_STEPS.md`: record Image display representation completion (read-only, raster + SVG best-effort, cover fit, texture cache, fallbacks), note commits/tests, and advance queue (remove/complete #1; keep 2,3,4 as appropriate).
- Create work log `work_logs/$(date +%Y-%m-%d_%H-%M)_image-display-representation.md` summarizing spec/approach, helpers, adapter/cache behavior, SVG best-effort/fallbacks, tests, and scope limits.
- Update shell README/manual smoke notes only if necessary to mention “Represent as → Image”.

- [ ] **Step 3: Commit**

```bash
git add PROJECT_STATE.md NEXT_STEPS.md work_logs/ hypergraph-easy-library/src/workspace_shell_dpg/README.md 2>&1 | true
git add -A
git commit -m "docs: record image display representation slice"
```

---

## Self-Review (against spec)

1. **Spec coverage:** read-only Image representation (`IMAGE_SPEC`, registry, menu/persist via existing `set_representation`) — Task 2; detection/decode (png/jpg/jpeg/gif static first frame/webp/bmp) + SVG best-effort + fallback reasons/messages — Task 1; cover UVs and resize reflow without re-decode — Tasks 1,3; adapter texture cache `(path,mtime,size)`/lifecycle and `draw_image` render/fallback — Task 3; verification/docs — Task 4. Out-of-scope items stated.
2. **Step scan:** each step has a concrete action and check (tests/commands with expected results, named signatures/interfaces, commits). No TBD/placeholder bodies.
3. **Type consistency:** `IMAGE_SPEC` id `image`, helper names/signatures (`is_image_candidate`, `decode_image_for_card`, `cover_uv`, `image_fallback_lines`) and cache key/shape consistent across tasks.
4. **Review Focus:** five items each pinned to specific Task 1/2/3 tests or implementation checks.
5. **Proportion:** plan specifies interfaces, behaviors, and test names/assertion intent without reproducing full implementations.
