# Seeing what is in a file (step 28) — 2026-12-28

**Asked:** "start step 28".

**Design:** `docs/design/slices/2026-12-28-seeing-files-design.md`. Tests were written first. `preview.py` and its tests are gone; `views.py`, `markdown.py` and `page.py` do its work, and `test_seeing_files.py` checks what the old tests checked and more. 7,728 readings of system files and damaged copies: none fails, half of them take less than 0.2 ms, the slowest 0.09 s. A trial picture showed too narrow gaps between coloured words; the size factor of the window was 1.188 instead of 1.164.

## Summary

**Step 28 is done: *Preview* now shows every file in a way that fits it.** Try it:

1. Right-click a file → *Represent as…* → **Preview**.
2. Pull its corner to make it bigger. You see more of the file.

| File | You see |
|---|---|
| source code, JSON, YAML… | coloured code |
| Markdown | headings, lists, tables, links |
| CSV, TSV | a table |
| pictures, SVG, fonts | the whole picture, or a sample |
| zip, tar, `log.gz` | the names in it, or the packed text |
| anything unknown | its bytes |

- **Two new looks:** *Bytes* works for every file. *Source text* shows Markdown, CSV and SVG as they are written.
- **Safe:** nothing in a file is run, and archives are not unpacked to your disk.
- **Quick:** many new previews appear one after another, so the window does not freeze.

I also fixed an older fault: all text was drawn 2 % wider than it was measured. Words now end where they should.

Good to know:

- You see only the beginning of a long file. "… goes on" marks the cut.
- PDF, video, sound and office files show bytes or their inner file names for now. They come in step 29.
- There are two new Python packages, Pygments and resvg-py. They are already installed in this project. In another copy, run `.venv/bin/pip install -e ".[dev]"`.

I tried it on 7,700 system files and damaged copies of them. One kind of broken `.gz` file crashed it; that is fixed.

All 1078 tests pass, and everything is committed.

10 of 32 steps done. Next is step 29: see PDF, video pictures, sound, office documents and SQLite tables.

Next: say "start step 29".
