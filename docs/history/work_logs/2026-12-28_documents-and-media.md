# PDF, video, sound, office documents, SQLite (step 29) — 2026-12-28

**Asked:** "start step 29".

**Design:** `docs/design/slices/2026-12-28-documents-and-media-design.md`. The tests were written before the code, but were first run together with it, so they were not seen failing. The window test did fail first, and showed that `mvKey_Prior` and `mvKey_Next` of DearPyGUI 2.3.1 (266, 267) are not what the window sends (517, 518). `Shelf` moved from `views.py` to `shelf.py` and got two background readers. Checked with files from `/usr/share` and `/usr/lib`, files made by LibreOffice and ffmpeg, and damaged copies: 275 readings in 4 s, none fails, the slowest is a PDF with 1.25 s.

## Summary

**Step 29 is done: *Preview* now also shows PDF, video, sound, office documents and SQLite databases.** Try it:

1. Right-click a PDF → *Represent as…* → **Preview**.
2. Press **PgDn** and **PgUp** to turn its pages.

| File | You see | PgDn / PgUp turns |
|---|---|---|
| PDF | a page | pages |
| video | length, size, six pictures from it | – |
| sound | length, artist, title, how loud it is | – |
| Word, Writer | headings, words, lists, tables | – |
| Excel, Calc | a sheet | sheets |
| PowerPoint, Impress | the words of a slide | slides |
| SQLite | the list of tables, then each table | tables |

- **The page is remembered** with the canvas, and Ctrl+Z works on it. *Next* and *Previous* are in the card's menu too.
- **The window does not wait.** These files are read in the background; until then you see "…".
- **Safe:** nothing is changed, run or fetched from the internet. A damaged PDF or video can only end the helper program, not the editor.

Good to know:

- The old formats doc, xls and ppt are not shown. The card says so.
- Office documents show their words and tables, not their exact layout.
- Video and sound are not played.
- PDF needs `poppler-utils`, and video and sound need `ffmpeg`. Both are already on this computer.
- If another program is using a database right now, its newest changes may be missing. The card says so.

I tried it on real files from this computer and on damaged copies: 275 readings, no crash. The window test found one fault: PgDn and PgUp did nothing at first, because the window toolkit has wrong numbers for these keys. That is fixed.

All 1104 tests pass, and everything is committed.

11 of 32 steps done. Next is step 30: edit text files with cursor, selection, copy, paste, undo and search.

Next: say "start step 30".
