# Properties/Attributes Representation (Read-only) — Design

**Date:** 2026-11-14  
**Branch:** `secondary-main`  
**Status:** Proposed (awaiting approval) — read-only representation, no filesystem writes

## 1. Goal

Add a read-only **Properties/attributes** representation for file-backed **file and folder** cards so users can inspect filesystem metadata directly in-card via **“Represent as…”**. Provide two views: **Properties** (human-friendly) and **Properties (raw)**, showing **Path, Kind/Type, Size, Modified**. The chosen representation persists as `representation_id` (existing view-state behavior); source files/folders are never modified.

## 2. Scope & decisions (confirmed)

- **Approach:** **A — two specs, one shared pure helper, one render path**.
- **Applicability:** file-backed **file and folder** cards (`source_path` present, `kind` in `{file, folder}`), same target class as Path/Preview. Not applicable to non-file-backed cards (e.g. virtual notes) unless they have file-backed source context.
- **Representations (two, selectable via “Represent as…”, persisted):**
  - **`properties` / label “Properties”** — human-friendly values.
  - **`properties_raw` / label “Properties (raw)”** — raw values for the same fields.
- **Fields shown (both views):** **Path**, **Kind/Type**, **Size**, **Modified**.
  - **Path:** card `source_path` (relative path within the opened folder).
  - **Kind/Type:** filesystem kind (**File** / **Folder**). For files, include a best-effort type/MIME when known (stdlib `mimetypes` guess from path/name; omit if unknown). Friendly uses readable labels; raw uses explicit raw values (e.g. `kind=file`, `mime=text/plain` or `mime=unknown`).
  - **Size:** for files, friendly is human-readable (e.g. `1.2 KB`, `3.4 MB`); raw is size in **bytes** (`1234 bytes` or integer form as specified consistently). For folders, **Size = “—”** in both views by default (directory entry size is not meaningful content size).
  - **Modified:** friendly is a readable **local** date/time (e.g. `YYYY-MM-DD HH:MM:SS`). Raw is the raw modification timestamp (e.g. epoch seconds with fractional precision as available, such as `st_mtime`).
- **Raw-values alternate:** provided as the separate **“Properties (raw)”** representation (no in-card toggle; switching is via “Represent as…” and persists).
- **Read-only:** filesystem remains read-only; no new `Dispatcher` commands beyond existing `set_representation`.
- **Defaults:** existing context defaults unchanged (files/folders keep current defaults unless user selects Properties/Properties (raw)).
- **Adapter rendering:** wrapped/clipped in-card text lines (same layout approach as preview/note text), reflowing on resize; no texture/pixel cache. Metadata is read on demand (stat per render/read is acceptable; helper may be called per redraw).

### Out of scope

- Editing metadata/attributes or writing to the filesystem/`.canvas` beyond representation selection.
- Recursive folder size/count computation.
- Extra/extended attributes (permissions/owner, hashes, EXIF) beyond the four agreed fields.
- New in-card toggle UI; a single combined friendly+raw card (separate representations chosen instead).
- `node_editor` APIs; any DearPyGUI usage in pure modules.

## 3. Architecture (Approach A)

### 3.1 Representation specs & registry

- Add/register **`PROPERTIES_SPEC`** in `workspace_shell_dpg/representation_defaults.py` (e.g. `id="properties"`, label `"Properties"`, `view_kind="properties"` or `card` as appropriate, `content_hint="source_path"`).
- Add/register **`PROPERTIES_RAW_SPEC`** (e.g. `id="properties_raw"`, label `"Properties (raw)"`, corresponding view kind/content hint).
- **Applicable to:** file-backed **file and folder** cards with non-empty `source_path` and `kind in {"file","folder"}` (consistent with existing file-backed applicability). **Not** applicable to non-file-backed cards.
- Register both in `default_registry()`; **context defaults unchanged**.

### 3.2 Pure helper module (DPG-free)

Create `workspace_shell_dpg/properties.py` (or equivalent) with no `dearpygui` imports:

- **Input:** `(folder, source_path, kind)` (and/or resolved context consistent with existing helpers like `preview`).
- **Resolve:** join `source_path` under `folder` (Path). Handle missing/empty `source_path` safely.
- **Read metadata (read-only):** use `os.stat`/`Path.stat` for size/mtime when available; derive kind from `kind` argument/filesystem as appropriate; best-effort MIME/type for **files** via `mimetypes.guess_type` (stdlib). Do not read file contents.
- **Format:** produce line lists for `mode="friendly"` and `mode="raw"` covering **Path, Kind/Type, Size, Modified** as specified above.
  - **Friendly:** human-readable size for files, readable local modified time, readable kind/type.
  - **Raw:** byte size for files, raw mtime value, explicit raw kind/type/mime fields.
  - **Folders:** Size “—” in both modes (default).
- **Fallbacks:** on missing path, stat/read errors, or unreadable targets, return clear in-card fallback line(s) (e.g. cannot read metadata / missing) without raising; partial availability may show available fields plus a clear unavailable indicator where sensible (builder to keep behavior clear and consistent).
- **Public API (suggested):** `properties_lines_for_card(folder, source_path, kind, mode="friendly") -> list[str]` (exact name/signature may be finalized in plan) returning display lines.

### 3.3 Adapter integration (DPG edge)

Modify `workspace_shell_dpg/adapter_dpg.py`:

- **Render path:** for `card.representation_id == "properties"` and `card.representation_id == "properties_raw"` with file-backed context/folder available:
  - obtain lines from the pure helper in friendly/raw mode respectively
  - draw as wrapped/clipped in-card text using existing text layout/drawing helpers (consistent with preview/note rendering), reflowing on resize
- **Failure/unavailable:** display helper-provided fallback lines in-card (no crash).
- **No behavior change** for existing representations. No caching requirement beyond correctness (stat-on-read acceptable). No new `Dispatcher` commands.

### 3.4 Menu / persistence

- “Represent as…” offers **Properties** and **Properties (raw)** for applicable file-backed file/folder cards via existing registry/menu flow.
- Selection dispatches/persists via existing `set_representation` and sidecar persistence (representation id only).

## 4. Error & edge cases

- **Missing/unreadable/stat-failed/not-found:** clear in-card fallback (e.g. cannot read properties/metadata) without crash.
- **Folders:** Kind/Type reflects folder; Size “—” in both modes; Modified shown if stat available.
- **Unknown MIME/type (files):** friendly omits or labels as unknown per formatting choice; raw reports unknown explicitly.
- **Symlinks/edge filesystem cases:** use `stat` behavior available (best-effort, read-only); do not follow into unsafe writes (none). Exact symlink presentation left to builder if encountered, but must not crash.
- **Degenerate/missing source_path:** treat as unavailable with clear fallback.

## 5. Verification

`./tasks.sh test` must be green. Pure helpers remain DPG-free.

- **Pure helper unit tests** (`properties.py`, DPG-free, `tmp_path`): friendly and raw formatting for a file (path/kind/type/size bytes vs human/mtime) and for a folder (Size “—”); missing/unreadable source yields clear fallback without exception.
- **Representation/registry/menu tests:** `properties` and `properties_raw` specs registered with expected ids/labels/applicability (file-backed files and folders, not non-file-backed notes); defaults unchanged; “Represent as → Properties/Properties (raw)” available for applicable cards and dispatches/persists `set_representation`.
- **Adapter/render behavior (as testable):** properties representations render through the text path with helper-provided lines (DPG-edge; unit coverage where feasible consistent with existing patterns).
- **Regression/coupling:** existing representation/preview/image/note/persistence tests remain green; no `dearpygui` imports in pure modules (incl. `properties.py`); no `node_editor` in `workspace_shell_dpg`.
- **Manual (optional):** DPG UI smoke to confirm friendly/raw switching, reflow on resize, and fallback display.

## 6. Alignment

- Fits the extensible representation system (specs + registry + menu + `set_representation` + drawlist rendering).
- Mirrors `preview.py`/`image_preview.py` pattern: pure classification/formatting logic with adapter-owned rendering.
- Respects project boundaries (read-only filesystem, DPG only at adapter edge, no `node_editor`).

## 7. Deferred / noted for later (per user)

- **#3 Open a portal destination:** portal targets/modes exist as scaffolded metadata/placeholders; navigation/enter and open-in-place projection behavior not implemented yet (placeholder frames only).
- **#4 Local `.canvas` images (not in folder):** sidecar-stored image assets/cards not supported today (current images are folder-backed `source_path`; `.canvas` stores view state/records). Requires a future source/storage/import design.
- **#5/#7 Old vs current comparison:** targeted review of what exists in legacy/other areas (`editor/`, `hypergraph_easy/*` canvas/store/listing and older group/container/tab/node-editor work) versus the current drawlist shell, to identify gaps/behaviors to carry forward — to be scoped separately.