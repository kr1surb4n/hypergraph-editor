# MIME-aware “Preview” Representation (Read-only) — Short Design

**Date:** 2026-11-11  
**Branch:** `secondary-main`  
**Status:** proposed (awaiting approval)

## Intent and why

Let users inspect file/folder contents directly on the canvas without leaving the shell and without modifying the filesystem. A single MIME-aware **Preview** representation (chosen via “Represent as…”) shows readable text for text-like files and a clear fallback for non-text/binary/unreadable cases and folders, reusing the existing wrapped/clipped, resize/reflow card rendering.

## Goals

- Add a read-only **Preview** representation for file-backed cards (files and folders).
- Render text-like file content in-card (wrapped, clipped, reflows on resize) using the existing Pillow/text layout and effective card size.
- Show clear read-only fallbacks for folders, non-text/binary, and unreadable/missing files.
- Keep filesystem read-only; derive preview content from disk (not persisted in `.canvas`).
- Persist only the chosen `representation_id` (existing view-state behavior).

## Non-goals / anti-goals

- No file edits, no writing preview content to disk or to `.canvas`.
- No rich renderers for images/PDF/media in this slice (future work).
- No background watchers/async loading; no heavy MIME dependencies.

## Constraints

- Pure modules (except DPG adapter edge) must not import `dearpygui`; no `node_editor` in `workspace_shell_dpg`.
- Committed view-state changes (representation switch) continue via `workspace_core.Dispatcher`/commands.
- Reuse existing wrapping/layout (`text_layout`) and effective size/resize behavior.
- Keep redraws responsive (capped reads, simple caching).

## Approaches considered

1. **Render-time read + small cache (chosen).** Pure helper resolves MIME/content per `source_path`; adapter renders preview from helper output with a cache keyed by `(path, mtime_ns, size, cap)`. Simple, read-only-correct, no stale state, minimal persistence impact.
2. **Load preview into card state on switch.** Fewer reads but risks staleness, needs refresh, and mixes derived content into state — rejected for this slice.
3. **Watcher/async loader.** Overkill; no infra — rejected.

## Decided (defaults for this slice)

1. **Representation:** id `preview`, label `Preview` (`view_kind="preview"`), applicable to file-backed cards with `source_path` and `kind` in `{file, folder}`. Registered in default registry; selectable via “Represent as…”.
2. **MIME/text detection (stdlib):** `mimetypes.guess_type(source_path)`. Text-like if MIME is `text/*` or common texty application types (e.g. `json`, `xml`, `javascript`, `x-yaml`, `toml`, `sql`, `csv`, `x-sh`, `x-httpd-php`, etc.). If unknown, sniff a small prefix (UTF-8 decode best-effort, no NUL bytes) to treat as text.
3. **Read/cap:** read-only, UTF-8 with `errors="replace"`; cap **16 KB or 200 lines** (whichever first) and append a clear `… (truncated)` marker when cut.
4. **Display (in-card, wrapped/clipped, reflow):**
   - text-like file → preview text
   - folder → `Folder: <name>` + `no text preview`
   - non-text/binary → `<MIME or unknown type> — no text preview`
   - unreadable/missing → short `Cannot read file` reason
5. **Performance:** pure helper (DPG-free) + adapter-level cache keyed by `(path, mtime_ns, size, cap)` to avoid rereads on unchanged files.

## Left to the builder

- Exact module placement/names (e.g. `preview.py` helper), final text-like MIME set/heuristic details, and cache structure/lifetime consistent with defaults.
- Render integration for `representation_id == "preview"` (and/or view kind) alongside existing note/path rendering.
- Tests (TDD): MIME/text classification, capped read/truncation, fallback messages (folder/binary/unreadable), and adapter/persistence behavior as needed; keep pure logic unit-tested. Run `./tasks.sh test` and coupling checks.
- Manual DPG smoke (environment permitting) for in-card preview, resize reflow, and Represent-as switching.

## Approval gate

No implementation until this design is approved. After approval: invoke `writing-plans` and proceed via the agreed execution workflow.