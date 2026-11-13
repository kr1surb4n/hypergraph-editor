# Properties/Attributes Representation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a read-only Properties/attributes representation for file-backed file and folder cards with two “Represent as…” options — “Properties” (human-friendly) and “Properties (raw)” — showing Path, Kind/Type, Size, and Modified, rendered in-card as wrapped text.

**Architecture:** (Approach A) Implement a pure DPG-free `workspace_shell_dpg/properties.py` helper that reads filesystem metadata (stat/path, best-effort MIME for files) and formats friendly/raw line lists, register two `RepresentationSpec`s in `representation_defaults.py` applicable to file-backed files/folders (defaults unchanged), and render `properties`/`properties_raw` in `adapter_dpg.py` via existing wrapped/clipped text drawing. No filesystem writes, no new dispatcher commands beyond existing `set_representation`.

**Tech Stack:** Python 3.13, `pathlib`/`os`/`stat`, `mimetypes`, `time`/`datetime`, pytest, existing `workspace_core.representations`/menu/dispatcher, DPG drawlist adapter (`workspace_shell_dpg`).

**Spec:** `docs/superpowers/specs/2026-11-14-properties-representation-design.md`

## Global Constraints

- Read-only: filesystem remains read-only in this slice; never write/modify opened folder contents or source files. No preview/metadata content persisted to `.canvas` (only `representation_id` persists via existing view-state flow).
- DPG/dearpygui usage only at the adapter edge (`adapter_dpg.py`); pure modules/helpers (`workspace_core`, `properties.py`, `representation_defaults.py`, `scene.py`, `persistence.py`, etc.) must not import `dearpygui`. No `node_editor` APIs in `workspace_shell_dpg`.
- Two representations, selectable via “Represent as…” and persisted via existing `set_representation`: **`properties`** label **“Properties”** (friendly), **`properties_raw`** label **“Properties (raw)”** (raw). Applicable to file-backed **file and folder** cards (`source_path` present, kind file/folder). Existing context defaults unchanged.
- Fields (both views): **Path**, **Kind/Type**, **Size**, **Modified**.
  - Path: `source_path` (relative path within opened folder).
  - Kind/Type: file vs folder; for files include best-effort MIME/type when known (stdlib `mimetypes.guess_type`). Friendly readable labels; raw explicit raw values (`kind=file`/`folder`, `Type: <mime|unknown>` for files, `Type: directory` for folders).
  - Size: files friendly human-readable (e.g. `B`, `KB`, `MB`), raw bytes; folders **`—`** in both modes by default.
  - Modified: friendly readable local `YYYY-MM-DD HH:MM:SS`; raw epoch seconds (`st_mtime`, raw numeric string).
- Missing/unreadable/stat-failed/missing source path → clear in-card fallback line(s), no crash/exception. Read-only stat/path/mimetype only (no file content reads).
- Adapter renders as wrapped/clipped in-card text (existing layout/reflow), no texture/pixel cache; on-demand read is acceptable.
- Style: plain-English comment above every function and above non-obvious logical steps; keep accurate. Conventional commits. Run `./tasks.sh test` before finishing/commits as specified.

## Review Focus

1. **Applicability & defaults:** Properties/Properties (raw) offered only for file-backed file/folder cards (not virtual notes/non-file-backed), selectable/persisted via existing `set_representation`, and existing context defaults unchanged. (Tested in Task 2.)
2. **Friendly vs raw correctness:** same four fields with correct mode-specific formatting — friendly human size/local time and readable kind/type vs raw bytes/epoch/explicit kind/type; folder Size is `—` in both modes. (Tested in Task 1.)
3. **MIME/type best-effort & unknowns:** file MIME guessed via stdlib without content reads; unknown/un-guessed MIME handled clearly (friendly omits or labels gracefully, raw reports `unknown`) without crash. (Tested in Task 1.)
4. **Missing/unreadable/stat failures:** missing/empty source path, missing file/folder, or stat/OS errors produce clear fallback line(s) and never raise during helper/render use. (Tested in Task 1.)
5. **Rendering branch isolation & boundaries:** `properties`/`properties_raw` render as wrapped/clipped text without affecting preview/image/note/default/portal branches; pure modules remain DPG-free; no filesystem writes. (Tested in Task 3 and Task 4 checks.)

## File Structure

- Create: `hypergraph-easy-library/src/workspace_shell_dpg/properties.py` — pure DPG-free helper to resolve path, read metadata, and format friendly/raw property lines/fallbacks.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py` — add/register `PROPERTIES_SPEC` and `PROPERTIES_RAW_SPEC` (file-backed file/folder applicability), keep defaults unchanged.
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py` — render `properties`/`properties_raw` cards as wrapped/clipped text from helper.
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_properties.py` (new) — helper formatting and fallbacks.
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py` (extend) — registry/menu applicability, dispatch/persistence of set_representation, defaults unchanged.
- Test: (optional, if added) `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_render.py` or adapter-focused pure-branch test only if feasible without live DPG; otherwise rely on helper/menu tests plus integration via full suite.
- Docs/state/log (Task 4): `PROJECT_STATE.md`, `NEXT_STEPS.md`, `work_logs/YYYY-MM-DD_HH-MM_properties-representation.md`, optionally `hypergraph-easy-library/src/workspace_shell_dpg/README.md`.

---

### Task 1: Pure properties helper — metadata formatting and fallbacks

**Files:**
- Create: `hypergraph-easy-library/src/workspace_shell_dpg/properties.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_properties.py`

**Interfaces (produces):**
- `properties_lines_for_card(folder: Path | str, source_path: str | None, kind: str, mode: str = "friendly") -> list[str]` in `workspace_shell_dpg.properties`.
  - `mode in {"friendly","raw"}` (treat unknown mode as friendly or handle safely; prefer explicit behavior).
  - Returns display lines for **Path, Kind/Type, Size, Modified** per spec.
  - Never raises on missing/unreadable/stat-failed inputs; returns clear fallback lines (e.g. `["Cannot read properties"]` or with reason).
- Helper functions (internal or small public) as needed for: human-readable file size, friendly local modified time formatting, MIME guess for files.

**Formatting rules (pin in tests):**
- Path line: `Path: {source_path}` (use provided `source_path` string/value as displayed path; if missing/empty, fallback).
- Friendly file: `Kind: File` or `Kind: File ({mime})` when MIME known; `Size: <human>` (e.g. `0 B`, `512 B`, `1.0 KB`, `1.5 MB` using 1024-based units, stable formatting); `Modified: YYYY-MM-DD HH:MM:SS` in local time.
- Friendly folder: `Kind: Folder`, `Size: —`, `Modified: YYYY-MM-DD HH:MM:SS` local time (if stat available).
- Raw file: `Kind: file`, `Type: {mime or unknown}`, `Size: {size_bytes} bytes`, `Modified: {st_mtime}` (numeric string from `stat_result.st_mtime`).
- Raw folder: `Kind: folder`, `Type: directory`, `Size: —`, `Modified: {st_mtime}`.
- Folders: Size is `—` in both modes. No file content reads.

- [ ] **Step 1: Write failing tests (friendly/raw formatting for file and folder)**

Create `test_workspace_shell_dpg_properties.py` using `tmp_path` (create real files/folders, set/know mtime via `os.utime` where needed):
- `test_properties_friendly_for_file_includes_path_kind_type_size_modified(tmp_path)` — create `tmp_path/"notes.txt"` with known bytes (e.g. 1536 bytes), `os.utime` to fixed mtime; assert lines include `Path: notes.txt`, `Kind: File` or `Kind: File (<mime>)` (text/plain acceptable if guessed), human size `1.5 KB` (or expected value for 1536), and `Modified:` formatted as local `YYYY-MM-DD HH:MM:SS` for that mtime.
- `test_properties_raw_for_file_includes_raw_fields(tmp_path)` — same file/stat setup; assert `Path: notes.txt`, `Kind: file`, `Type: text/plain` or `Type: unknown` (accept either only if mimetypes varies? prefer deterministic: use `.txt` expecting `text/plain` where available, else assert `Type:` present; better pin by using extension with stable guess like `.txt`/`.json`), `Size: 1536 bytes`, `Modified: <st_mtime numeric>`.
- `test_properties_friendly_for_folder_shows_dash_size(tmp_path)` — create folder `tmp_path/"docs"`; assert `Path: docs`, `Kind: Folder`, `Size: —`, and `Modified:` present.
- `test_properties_raw_for_folder_shows_directory_and_dash_size(tmp_path)` — assert `Kind: folder`, `Type: directory`, `Size: —`, `Modified:` numeric present.

- [ ] **Step 2: Run to verify failure**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_properties.py -v`  
Expected: FAIL (module/function missing).

- [ ] **Step 3: Write failing tests (fallbacks and edge cases)**

Add:
- `test_properties_missing_source_path_returns_clear_fallback(tmp_path)` — `properties_lines_for_card(tmp_path, None, "file", "friendly")` and/or empty string returns fallback lines containing `Cannot read properties` (no exception).
- `test_properties_missing_file_returns_clear_fallback(tmp_path)` — source_path `"gone.txt"` not present returns clear fallback, no exception, for both friendly and raw.
- `test_properties_stat_failure_returns_clear_fallback(tmp_path, monkeypatch)` (or equivalent safe approach) — simulate `Path.stat` raising `OSError` and assert clear fallback lines, no exception.

- [ ] **Step 4: Run to verify failure**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_properties.py -v`  
Expected: FAIL on not-yet-implemented behavior.

- [ ] **Step 5: Implement minimal code**

- Create `properties.py` with plain-English comments above every function and non-obvious steps. Implement `properties_lines_for_card(folder, source_path, kind, mode="friendly") -> list[str]`:
  - resolve/validate source path under folder; on missing/empty return `["Cannot read properties", "missing source path"]` (or clear equivalent).
  - `try` stat resolved path; on `OSError`/failure return `["Cannot read properties"]` (optionally include short reason) without raising.
  - determine file vs folder from `kind` and/or `path.is_dir()` consistently; build Path/Kind/Type/Size/Modified lines for friendly vs raw per spec.
  - human size helper: 1024-based units (`B`, `KB`, `MB`, `GB`, `TB`) with stable formatting (e.g. integer bytes for B, one decimal for >=KB).
  - friendly modified: `time.localtime(st_mtime)` formatted `YYYY-MM-DD HH:MM:SS`. raw modified: `str(stat.st_mtime)` (or stable numeric form).
  - MIME for files: `mimetypes.guess_type(source_path or path.name)[0]`; friendly includes in `Kind: File ({mime})` only when known, else `Kind: File`; raw uses `Type: {mime or "unknown"}`.
  - folders: `Size: —` in both modes; friendly `Kind: Folder`, raw `Kind: folder`, `Type: directory`.
- Keep DPG-free; no file content reads.

- [ ] **Step 6: Run tests to verify pass**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_properties.py -v`  
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/properties.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_properties.py
git commit -m "feat(shell): add pure properties metadata helper"
```

---

### Task 2: Register Properties representations and menu applicability

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py`
- Test: `hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py`

**Interfaces (produces):**
- `PROPERTIES_SPEC = RepresentationSpec(id="properties", label="Properties", applicable=<file-backed file/folder>, priority=10, is_fallback=False, view_kind="properties", content_hint="source_path")` registered in `default_registry()`.
- `PROPERTIES_RAW_SPEC = RepresentationSpec(id="properties_raw", label="Properties (raw)", applicable=<same>, priority=10, is_fallback=False, view_kind="properties", content_hint="source_path")` registered in `default_registry()`.
- Defaults unchanged (`note -> virtual_note`, `file -> path_name`, `folder -> path_name`).
- “Represent as…” for applicable file/folder cards includes “Properties” and “Properties (raw)” and dispatches `set_representation` to `properties` / `properties_raw`.

- [ ] **Step 1: Write failing tests**

In `test_workspace_shell_dpg_representations.py` add:
- `test_represent_as_menu_offers_properties_for_file_and_folder_cards()` — file-backed file card and file-backed folder card both show “Properties” and “Properties (raw)” in submenu.
- `test_represent_as_menu_dispatches_properties_and_properties_raw()` — selecting each builds/dispatches `set_representation` with `representation_id` `properties` / `properties_raw` and updates scene card.
- `test_represent_as_menu_does_not_offer_properties_for_virtual_notes()` — note card without file-backed source does not offer Properties/Properties (raw).
- `test_default_registry_registers_properties_specs_and_keeps_defaults()` — registry has ids `properties` and `properties_raw` with expected labels/applicability/view_kind; `resolve_default` for file/folder contexts remains `path_name`.

- [ ] **Step 2: Run to verify failure**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py -v -k "properties"`  
Expected: FAIL.

- [ ] **Step 3: Implement minimal code**

- In `representation_defaults.py`: reuse or define file-backed applicability predicate (same condition as `_applies_to_file_backed`: non-empty `source_path` and kind in `{file, folder}`) for `PROPERTIES_SPEC` and `PROPERTIES_RAW_SPEC`. Define both specs with ids/labels/view_kind/content_hint as specified and register in `default_registry()` without changing `set_context_default` calls.
- Keep module DPG-free and follow existing style/comments.

- [ ] **Step 4: Run tests to verify pass**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py -v`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py
git commit -m "feat(shell): register properties representations"
```

---

### Task 3: Adapter rendering for Properties representations

**Files:**
- Modify: `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py`

**Interfaces (consumes/produces):**
- Consumes: `properties_lines_for_card` from `workspace_shell_dpg.properties` (Task 1), representation ids `properties`/`properties_raw` (Task 2).
- Produces: render branch for `card.representation_id == "properties"` (friendly) and `"properties_raw"` (raw) drawing wrapped/clipped in-card text lines; clear fallback text on helper/unavailable cases as returned by helper; no change to other branches.

- [ ] **Step 1: Add failing test if feasible (optional, pure/helper-level)**

If a DPG-free render-branch seam exists, add a small test; otherwise skip direct render-unit test (DPG edge) and rely on Task 1/2 tests plus full-suite regression. (Implementer: do not require live DPG; prefer existing project patterns.)

- [ ] **Step 2: Implement render branch**

- Import `properties_lines_for_card` in `adapter_dpg.py`.
- In `render(...)`, add handling for properties representations in the per-card draw logic (before or alongside other content branches, ensuring portal/image/preview/note/default behavior unchanged): when `card.representation_id == "properties"` or `"properties_raw"` and `folder` is available (or handle missing folder gracefully), compute `mode = "raw" if card.representation_id == "properties_raw" else "friendly"`, get lines via `properties_lines_for_card(folder, card.source_path, card.kind, mode=mode)`, and draw with `_draw_card_text_lines` using `"\n".join(lines)` (clipped/wrapped to card). If folder is `None`, render clear fallback (e.g. `["Cannot read properties"]`).
- Keep selection/border/fill behavior consistent with other cards. No new caches/state required.

- [ ] **Step 3: Run focused and full tests**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && .venv/bin/pytest hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_properties.py hypergraph-easy-library/tests/unit/test_workspace_shell_dpg_representations.py -v`  
Expected: PASS.  
Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && ./tasks.sh test`  
Expected: PASS (all green).

- [ ] **Step 4: Commit**

```bash
git add hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py
git commit -m "feat(shell): render properties representations in drawlist"
```

(Include only changed files; if no adapter-specific test file added, do not invent one.)

---

### Task 4: Verification, docs/state alignment, and cleanup

**Files:**
- Modify: `PROJECT_STATE.md`, `NEXT_STEPS.md`
- Modify (only if needed): `hypergraph-easy-library/src/workspace_shell_dpg/README.md`
- Create: `work_logs/YYYY-MM-DD_HH-MM_properties-representation.md`

- [ ] **Step 1: Run full verification and coupling checks**

Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && ./tasks.sh test`  
Expected: PASS.

Run coupling checks:
```bash
cd /home/kris/00___Castle/07__WorkShops/hypergraph && \
rg -n "import dearpygui|from dearpygui" hypergraph-easy-library/src/workspace_core hypergraph-easy-library/src/workspace_shell_dpg/properties.py hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py hypergraph-easy-library/src/workspace_shell_dpg/scene.py hypergraph-easy-library/src/workspace_shell_dpg/persistence.py hypergraph-easy-library/src/workspace_shell_dpg/folder_scene.py hypergraph-easy-library/src/workspace_shell_dpg/canvas_state.py
```
Expected: no matches.  
Run: `cd /home/kris/00___Castle/07__WorkShops/hypergraph && rg -n "node_editor" hypergraph-easy-library/src/workspace_shell_dpg`  
Expected: no matches.

- [ ] **Step 2: Update state/queue docs**

- `PROJECT_STATE.md`: record completion of Properties/attributes representation (read-only): `properties`/`properties_raw` for file-backed files/folders showing Path/Kind-Type/Size/Modified (friendly human/local vs raw bytes/epoch/explicit), pure helper, adapter text rendering, defaults unchanged, read-only; note commits/HEAD and test count; manual DPG smoke not run if applicable.
- `NEXT_STEPS.md`: mark **#1 Properties/attributes representation (read-only first)** done and renumber/keep remaining queue: **#1 Ephemeral helper UX** (or next as appropriate), **#2 Further canvas/portal UI/behavior** follow-ups (#3 open destination, #4 local `.canvas` images still deferred/noted as before). Keep deferred items (#3/#4/#5/#7 comparisons) consistent with prior notes.

- [ ] **Step 3: Add work log**

Create `work_logs/YYYY-MM-DD_HH-MM_properties-representation.md` (current time) summarizing spec/approach, helper formatting rules, specs/menu, adapter render, tests/coupling results, and out-of-scope/deferred items.

- [ ] **Step 4: Optional README touch**

Update `hypergraph-easy-library/src/workspace_shell_dpg/README.md` only if needed to mention “Represent as → Properties / Properties (raw)” (accurate, minimal).

- [ ] **Step 5: Commit**

```bash
git add PROJECT_STATE.md NEXT_STEPS.md work_logs/*properties-representation*.md hypergraph-easy-library/src/workspace_shell_dpg/README.md
git commit -m "docs: record properties representation slice"
```

(Include README only if modified. Do not commit `.superpowers/` or `hypergraph-easy-library/src/.canvas/`.)

## Notes for implementers

- Follow TDD (red/green) per task; keep commits logically scoped.
- Keep friendly/raw field sets aligned (same four fields) and folder Size as `—` in both modes.
- Use stdlib only for metadata/type guessing in pure helper (no extra deps, no file content reads).
- Manual DPG UI smoke recommended but may be environment-limited; record status in log/state.
