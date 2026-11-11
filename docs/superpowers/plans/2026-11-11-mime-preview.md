# MIME-aware “Preview” Representation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a read-only MIME-aware “Preview” representation for file-backed cards that renders capped, wrapped text for text-like files and clear fallbacks for folders/non-text/unreadable files.

**Architecture:** Introduce a pure DPG-free preview helper that classifies by MIME/sniff and reads capped UTF-8 text from disk, register a `preview` representation applicable to file-backed files/folders, and render preview cards in the drawlist adapter with Pillow layout/reflow and a small render-time cache keyed by file metadata. Filesystem stays read-only and preview content is never persisted.

**Tech Stack:** Python 3.13, pytest, stdlib `mimetypes`/`pathlib`, Pillow (existing `text_layout`), DearPyGUI adapter edge only, `workspace_core` representation contracts.

**Spec:** `docs/superpowers/specs/2026-11-11-mime-preview-design.md`

## Global Constraints

- Filesystem remains read-only in this slice; never write/modify source files and never persist preview content to `.canvas` (persist only view state such as `representation_id`).
- Pure modules (`workspace_core`, and `workspace_shell_dpg` helpers except the DPG adapter edge) must not import `dearpygui`. No `node_editor` APIs in `workspace_shell_dpg`.
- Committed view-state changes continue via `workspace_core.Dispatcher`/commands; only transient interaction/preview state lives outside commands.
- Read-only preview: UTF-8 with `errors="replace"`; cap at **16 KB** or **200 lines** (whichever first) and append `… (truncated)` when cut.
- MIME/text detection uses stdlib `mimetypes.guess_type` plus a small texty-application set and a no-NUL UTF-8 sniff fallback for unknown MIME (no heavy deps).
- Reuse existing wrapped/clipped rendering and resize reflow (`text_layout`, effective card size). Keep redraws responsive with a cache keyed by `(path, mtime_ns, size, cap)`.
- Plain-English comment above every function and above non-obvious logical steps; keep comments accurate. Conventional commits; run `./tasks.sh test` before finishing.

## Review Focus

- **Binary/NUL content shown as garbled text:** a file with NUL bytes (or clearly non-text bytes) must render a clear no-text fallback (not mojibake/garbled body). → Task 1 test `test_preview_lines_binary_file_with_nul_returns_fallback`.
- **Large text not capped:** a text file larger than 16 KB or longer than 200 lines must be cut to the cap and include the exact `… (truncated)` marker, without reading/rendering the whole file as unbounded content. → Task 1 tests `test_preview_lines_truncates_by_line_count` and `test_preview_lines_truncates_by_byte_limit`.
- **Unreadable/missing file crashes render:** a missing or unreadable source must produce a short `Cannot read file` fallback (not raise into the UI). → Task 1 test `test_preview_lines_missing_or_unreadable_returns_cannot_read_fallback`.
- **Folder treated as file read:** a folder card must show a folder fallback (e.g. `Folder: <name>` / `no text preview`) and must not attempt to read directory bytes. → Task 1 test `test_preview_lines_folder_returns_folder_fallback`.
- **Common text types misclassified as binary:** text-like inputs such as `application/json` or unknown-MIME UTF-8 text without NUL bytes must render as text preview. → Task 1 tests `test_preview_lines_json_file_renders_text` and `test_preview_lines_unknown_mime_utf8_without_nul_renders_text`.

---

## File Structure

- Create: `hypergraph-easy-library/src/workspace_shell_dpg/preview.py` — pure, DPG-free helpers to classify MIME/text-likeness and produce capped preview/fallback lines for a file-backed card.
- Create: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_preview.py` — unit tests for classification, capped reads, truncation, and fallbacks.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py` — add/register `PREVIEW_SPEC` (id `preview`, label `Preview`) and keep defaults stable.
- Modify: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py` (and/or menu tests) — assert Preview appears for file-backed cards and can be selected.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py` — render preview cards via helper+`text_layout` with a small metadata-keyed cache.
- Modify (only if needed): `hypergraph-easy-library/src/workspace_shell_dpg/README.md`, `PROJECT_STATE.md`, `NEXT_STEPS.md`, `docs/tutorials/extending-representations.md` — keep docs accurate if behavior/API claims change.

### Task 1: Pure preview helper (classification, capped read, fallbacks)

**Files:**
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/preview.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_preview.py`

**Interfaces:**
- Produces: `preview_lines_for_card(folder: Path | str, source_path: str | None, kind: str, max_bytes: int = 16384, max_lines: int = 200) -> list[str]` returning in-card display lines (text content or fallback). Uses `mimetypes.guess_type`, treats `text/*` and a texty application set (at least `application/json`, `application/xml`, `application/javascript`, `application/x-javascript`, `application/x-yaml`, `application/yaml`, `application/toml`, `application/sql`, `application/csv`, `application/x-sh`, `application/x-httpd-php`, `application/xhtml+xml`, `image/svg+xml` treated as text-like) as text; for unknown MIME sniffs a prefix (UTF-8 decode, reject if NUL present). Text read with `encoding="utf-8", errors="replace"`, capped to `max_bytes` or `max_lines` (whichever first) appending `… (truncated)` when cut. Folder (`kind=="folder"`) → fallback like `["Folder: <name>", "no text preview"]`. Non-text/binary/unreadable/missing → clear fallback lines including MIME-or-unknown and/or `Cannot read file` as specified.

- [ ] **Step 1: Write the failing tests**

Create `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_preview.py` with tests that pin behavior (use `tmp_path`): `test_preview_lines_folder_returns_folder_fallback` (kind folder -> contains `Folder:` and `no text preview`), `test_preview_lines_json_file_renders_text` (file with `.json`/json content returns text lines), `test_preview_lines_unknown_mime_utf8_without_nul_renders_text` (extensionless/unknown mime, utf-8, no NUL -> text), `test_preview_lines_binary_file_with_nul_returns_fallback` (bytes with `\x00` -> fallback, no garbled body expectation violated), `test_preview_lines_truncates_by_line_count` (>200 lines -> 200 content lines? or capped with final `… (truncated)` present and total bounded), `test_preview_lines_truncates_by_byte_limit` (>16384 bytes -> contains `… (truncated)`), `test_preview_lines_missing_or_unreadable_returns_cannot_read_fallback` (missing path -> includes `Cannot read file`). Import from `workspace_shell_dpg.preview`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_preview.py -v`
Expected: FAIL (module/function missing).

- [ ] **Step 3: Implement `preview.py` minimally to satisfy the interface and tests**

Create `hypergraph-easy-library/src/workspace_shell_dpg/preview.py` (no `dearpygui`). Implement `preview_lines_for_card(...)` with helpers as needed (e.g. resolve path under folder, guess mime, decide text-like, capped read returning lines + truncated flag, format fallbacks). Ensure NUL-byte content treated as non-text; folder never read as file; errors caught to return `Cannot read file` fallback.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_preview.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/preview.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_preview.py
git commit -m "feat(shell): add MIME-aware preview content helper"
```

### Task 2: Register “Preview” representation and menu applicability

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py`

**Interfaces:**
- Produces: `PREVIEW_SPEC = RepresentationSpec(id="preview", label="Preview", applicable=<file-backed file or folder with source_path>, priority=10, is_fallback=False, view_kind="preview", content_hint="source_path")` (exact priority/value choices consistent with existing specs) registered in `default_registry()`. “Represent as…” for file-backed cards includes “Preview”.

- [ ] **Step 1: Write the failing tests**

Add to `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py`: (a) file-backed file card menu includes “Preview” in Represent-as submenu and selecting it builds/dispatches `set_representation` to `preview`; (b) file-backed folder card menu includes “Preview”; (c) plain/virtual note without source_path does not offer Preview (as applicable). Use existing helpers/patterns (`default_registry()`, `build_context_menu`, `SceneState`+`Dispatcher`).

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py -v`
Expected: FAIL (Preview missing).

- [ ] **Step 3: Implement registration/applicability**

In `representation_defaults.py`, add predicate (file-backed: `source_path` truthy and `kind in ("file","folder")`, reusing/aligning with existing logic) and `PREVIEW_SPEC` with `id="preview"`, `label="Preview"`, `view_kind="preview"`, `content_hint="source_path"`; register in `default_registry()` without changing existing context defaults.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_menu.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py
git commit -m "feat(shell): register MIME-aware preview representation"
```

### Task 3: Adapter render integration with cache and reflow

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py`
- (Optional, if extracted for testability) Create: small pure cache helper in `preview.py` or `adapter_dpg`-adjacent pure module — only if needed for unit tests; prefer keeping logic in `preview.py`.

**Interfaces:**
- Produces: render path for cards where `card.representation_id == "preview"` (and/or preview view kind) that draws preview/fallback lines wrapped/clipped with `layout_note_text`/`load_note_font` using effective position/size (reflow on resize), reading via `preview_lines_for_card` against `state["folder"]`/resolved folder and `card.source_path`. Uses a render-time cache keyed by `(resolved_path_str, mtime_ns, size, 16384, 200)` (invalidate on mtime/size change). Non-preview cards keep existing behavior.

- [ ] **Step 1: Add/adjust tests for pure behavior if extracting cache helper**

If you extract a pure cache-key or cache-get helper (e.g. `preview_cache_key(path, max_bytes, max_lines)` / pure dict wrapper) add a small unit test; otherwise skip creating untestable DPG-only tests and rely on Task 1 + existing render tests staying green.

- [ ] **Step 2: Implement render integration**

In `adapter_dpg.py`: import/use `preview_lines_for_card`; add a small session cache (e.g. in `state` or closure) keyed by `(str(resolved_path), mtime_ns, size, 16384, 200)`; in `render(...)`/draw loop, when card is preview and has `source_path`, resolve path under `folder` context passed in or accessible (thread folder into render or closure as needed without breaking existing call sites), fetch/calc preview lines, join/wrap via `layout_note_text` like notes using effective size/padding/zoom-consistent metrics; draw fallback/text lines. Ensure folders/unreadable/binary handled by helper output. Do not read on non-preview cards.

- [ ] **Step 3: Run focused and related tests**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_preview.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_persistence.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_scene.py -v`
Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py
# include any extracted helper/test files if created
git commit -m "feat(shell): render MIME-aware file preview in cards"
```

### Task 4: Verification, docs/state alignment, and cleanup

**Files:**
- Modify (if needed): `hypergraph-easy-library/src/workspace_shell_dpg/README.md`
- Modify (if needed): `docs/tutorials/extending-representations.md`
- Modify: `PROJECT_STATE.md`, `NEXT_STEPS.md`
- Create: `work_logs/YYYY-MM-DD_HH-MM_mime-preview.md` (per repo workflow)

**Interfaces:**
- Produces: green full suite, clean coupling checks, accurate docs/state for the preview slice.

- [ ] **Step 1: Run unit and full verification**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && ./tasks.sh test`
Expected: PASS (all tests green).

- [ ] **Step 2: Run coupling/sanity checks**

Run:
`cd /home/kris/00___Castle/07__WorkShops/hypergraph && rg -n "import dearpygui|from dearpygui" hypergraph-easy-library/src/workspace_core hypergraph-easy-library/src/workspace_shell_dpg/preview.py hypergraph-easy-library/src/workspace_shell_dpg/scene.py hypergraph-easy-library/src/workspace_shell_dpg/gestures.py hypergraph-easy-library/src/workspace_shell_dpg/hittest.py hypergraph-easy-library/src/workspace_shell_dpg/menu.py hypergraph-easy-library/src/workspace_shell_dpg/persistence.py hypergraph-easy-library/src/workspace_shell_dpg/folder_scene.py hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py hypergraph-easy-library/src/workspace_shell_dpg/text_layout.py 2>&1; echo "---"; rg -n "node_editor" hypergraph-easy-library/src/workspace_shell_dpg 2>&1`
Expected: no matches.

- [ ] **Step 3: Update docs/state and add work log**

Update README smoke checklist to mention Preview (Represent as → Preview, text/fallback, reflow) if helpful; update tutorial only if claims/APIs became inaccurate. Update `PROJECT_STATE.md`/`NEXT_STEPS.md` to record MIME-aware Preview completion (branch/HEAD/tests) and advance queue. Add concise work log in `work_logs/` (slice, commits, tests/checks, manual smoke status).

- [ ] **Step 4: Commit docs/state updates**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/README.md docs/tutorials/extending-representations.md PROJECT_STATE.md NEXT_STEPS.md work_logs/*mime-preview*.md
git commit -m "docs: record MIME-aware preview slice"
```

(Adjust paths to only files actually changed; do not commit unrelated/untracked artifacts like `.canvas` runtime data.)

## Self-Review

- Spec coverage: MIME-aware Preview rep for file+folder, in-card wrapped/clipped reflow, text-like render, folder/non-text/unreadable fallbacks, stdlib detection+sniff, UTF-8 replace, 16 KB/200 lines + `… (truncated)`, read-only/no persistence of content, render-time helper+cache — covered by Tasks 1–4.
- Steps are TDD/atomic with checkable commands and exact key values (`preview`, `Preview`, 16384, 200, `… (truncated)`).
- Types/signatures consistent (`preview_lines_for_card(folder, source_path, kind, max_bytes=16384, max_lines=200) -> list[str]`, `PREVIEW_SPEC`, `set_representation` flow unchanged).
- Review Focus: 5 cases assigned to Task 1 tests.
- Plan stays decision-focused (signatures, values, file responsibilities) without full implementation transcripts.
