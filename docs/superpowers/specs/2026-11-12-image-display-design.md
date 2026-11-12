# Image Display Representation (Read-Only) — Design

**Date:** 2026-11-12  
**Branch:** `secondary-main`  
**Status:** Approved (brainstorm) — read-only representation, no filesystem writes

## 1. Goal

Add a **read-only “Image display”** representation for file-backed **file** cards so supported images render as pictures in-card, selectable via **Represent as…**. The chosen representation persists as `representation_id` (existing view-state persistence); **source files and decoded pixels/textures are never written or persisted**.

## 2. Scope & decisions

- **Approach:** **B — Pure image helper + adapter texture/cache layer**.
- **Applicability:** file-backed **file** cards that are image candidates (not folders). Selected via existing “Represent as…” / `set_representation` flow.
- **Formats:** raster **png, jpg/jpeg, gif, webp, bmp**.
- **Animated GIF:** render **static first frame** only.
- **SVG:** **best-effort** — render as an image if a supported renderer is available in the environment; otherwise show a clear in-card fallback (no crash). No specific SVG dependency required for this slice.
- **Fit:** **cover/fill** inside the resizable card, **preserve aspect ratio** (crop edges as needed). Reflows on resize/zoom/redraw (same fit behavior).
- **Failure/unavailable:** when not displayable (unsupported/unknown format, unreadable/missing file, decode error, or SVG with no renderer) show a **clear in-card fallback message** and remain in the Image representation.
- **Read-only:** filesystem remains read-only; no new `Dispatcher` commands beyond existing `set_representation`.

### Out of scope

- Editing/annotation, in-image zoom/pan, animation playback.
- EXIF orientation handling beyond Pillow defaults/trivial behavior.
- Persisting decoded pixels/textures.
- Guaranteed SVG rendering without an available renderer.
- `node_editor` APIs; any DearPyGUI usage in pure modules.

## 3. Architecture (Approach B)

### 3.1 Representation spec & registry

- Add/register **`IMAGE_SPEC`** in `workspace_shell_dpg/representation_defaults.py` (e.g. `id="image"`, label `"Image"` / `"Image display"` as chosen consistently).
- **Applicable to:** file-backed **file** cards (`kind == "file"` and `source_path` present) that are detected as image candidates. **Not** applicable to folders or non-candidate files (as determined by detection helper).
- Register in `default_registry()`; **context defaults unchanged** (files/folders keep existing defaults unless user selects Image).

### 3.2 Pure helper module (DPG-free)

Create `workspace_shell_dpg/image_preview.py` (or equivalent) with no `dearpygui` imports:

- **Detection/applicability:** helper(s) to identify image candidates by extension/MIME for supported raster types (**.png, .jpg, .jpeg, .gif, .webp, .bmp**) and **.svg**.
- **Decode/load:** given `(folder, source_path)`/resolved path, return either decoded image data `(rgba_buffer, width, height)` or a failure/fallback reason.
  - **Raster:** open with **Pillow**, select **first frame** for animated/multi-frame images, normalize to **RGBA**.
  - **SVG (best-effort):** attempt rasterization only if a supported renderer is available (e.g. importable/usable known renderer such as `cairosvg` or other available path); on success return RGBA pixels. If unavailable or fails, return an **unavailable/failure** result (no crash).
  - Read-only; unreadable/missing/corrupt/unsupported → failure result.
- **Cover-fit crop / UVs:** given image size `(iw, ih)` and target draw rect `(tw, th)`, compute **cover** (preserve aspect ratio, `scale = max(tw/iw, th/ih)`, center-crop) and produce **UVs** `(u0, v0, u1, v1)` in `[0,1]` for `dpg.draw_image`. Guard degenerate sizes safely.
- **Fallback info:** produce a clear in-card fallback message/reason (e.g. “Cannot display image”, “Unsupported image format”, “SVG renderer unavailable”, “Cannot read file”) for display in the adapter.

### 3.3 Adapter integration (DPG edge)

Modify `workspace_shell_dpg/adapter_dpg.py`:

- **Session image cache** in state (e.g. `state["image_cache"]`, threaded into `render`), keyed by **`(resolved_path_str, mtime_ns, file_size)`**. Entries map to cached texture metadata (DPG texture tag + `(iw, ih)`) for successful decodes.
- **Texture management:** own a texture registry and create/upload textures from decoded RGBA data. On cache miss or file-version change, replace/delete any superseded texture to avoid leaks, decode via pure helper, and cache on success. **Re-decode/re-upload only on file version change**; session teardown relies on DPG context cleanup (acceptable).
- **Render path:** for `card.representation_id == "image"` with file-backed context/folder:
  - Resolve source under opened folder, check file identity/version, and obtain texture+dims or fallback reason.
  - **Success:** compute draw rect from effective card pos/size and camera; compute **cover UVs** from cached image dims and target pixel size (respecting zoom) via pure helper; draw with `dpg.draw_image(texture_tag, pmin, pmax, uv_min, uv_max, parent=drawlist)`. On resize/zoom, recompute rect/UVs only (no re-decode).
  - **Failure/unavailable:** draw clear in-card fallback message (wrapped/clipped within card) with no crash.
- **No behavior change** for non-image cards. No new `Dispatcher` commands; `set_representation` continues to persist choice.

## 4. Error & edge cases

- **Unreadable/missing/permission error:** clear fallback message (e.g. cannot read/display), no crash.
- **Unsupported/non-image content:** clear fallback (e.g. unsupported image format).
- **Decode failure/corrupt data:** clear fallback, no crash.
- **SVG with no available renderer:** clear fallback (e.g. SVG renderer unavailable); remain in Image representation.
- **Animated GIF:** static first frame only.
- **Degenerate sizes** (zero/negative image or draw rect): handle safely (no harmful draw; fallback or no-op as appropriate).
- **Folders:** Image spec not applicable/offered.

## 5. Verification / tests

`./tasks.sh test` must be green. Pure helpers remain DPG-free.

- **Pure helper unit tests** (`image_preview.py`, DPG-free, `tmp_path`, Pillow-generated fixtures):
  - Detection/applicability for supported raster extensions/types and `.svg`; reject obvious non-candidates as appropriate.
  - Raster decode (png/jpg/jpeg/webp/bmp, gif first frame) → RGBA + correct dimensions.
  - Failures: missing/unreadable, unsupported/corrupt, and **SVG best-effort unavailable** path return clean fallback result (**must not require** a specific SVG renderer installed).
  - Cover UV math for varied aspect ratios and degenerate guards.
- **Representation/registry/menu tests:**
  - `IMAGE_SPEC` registered with expected id/label/applicability (file-backed image candidates, not folders/non-candidates); defaults unchanged.
  - “Represent as → Image” available for applicable image files and selecting it dispatches/persists `set_representation` to `image`.
- **Regression:** existing preview/path/note/representation/persistence tests remain green; non-image render behavior unchanged.
- **Coupling checks:** no `dearpygui` in pure modules (incl. `image_preview.py`); no `node_editor` in `workspace_shell_dpg`.
- **Manual:** DPG UI smoke optional (adapter texture/render is DPG-edge).

## 6. Alignment

- Fits the extensible representation system (spec + registry + menu + `set_representation` + drawlist rendering hints/paths).
- Mirrors the `preview.py` pattern: pure classification/decode/logic with adapter-owned rendering/caching.
- Respects project boundaries (read-only filesystem, DPG only at adapter edge, no `node_editor`).

## 7. Risks / notes

- **SVG variability:** best-effort rendering depends on environment; fallback path must be reliable and tested without external SVG deps.
- **Texture lifecycle:** cache must replace/delete superseded textures to avoid leaks across file updates; keep logic simple for session scope.
- **Large images:** decode/upload cost paid on (first) load per file version; acceptable for read-only slice, can be optimized later if needed.
- **Applicability vs decode:** spec/menu applicability is candidate-based; runtime decode still owns final fallback on unexpected content.
