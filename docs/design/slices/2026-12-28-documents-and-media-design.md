# PDF, video, sound, office documents, SQLite (step 29) — design

**In one sentence:** *Preview* also shows files that need more work, and one can turn their pages.

**From the approved plan:** "see PDF, video pictures, sound, office documents, SQLite tables".

| File | Preview | Its pages |
|---|---|---|
| PDF | a picture of a page | pages |
| video | length and size, six pictures from beginning to end | – |
| sound | length, artist, title, and its loudness as a curve | – |
| Word, Writer (docx, odt) | headings, words, lists, tables | – |
| Excel, Calc (xlsx, ods) | a sheet with its letters and numbers | sheets |
| PowerPoint, Impress (pptx, odp) | the words of a slide | slides |
| SQLite, whatever its ending | the tables and how many rows they have; then each table | tables |

**Turning pages:** PgDn and PgUp for a chosen card, or *Next* and *Previous* in its menu. The page is remembered with the canvas, and Ctrl+Z works.

## Rules

- **The window never waits.** Such files are read in the background. Until then the card shows "…", or what it showed before.
- **Other programs do the hard work:** `pdftoppm` (Poppler) and `ffmpeg`. A damaged file can only end that program, not the editor. They get 20 seconds and limited memory. If one is missing, the card says which.
- **Nothing is changed or fetched.** Databases are opened in a way that writes nothing, not even a lock beside the file. ffmpeg may read files only, no addresses. Macros are not even looked at.
- The pictures lie in a temporary folder that goes when the window closes.

## Not in this step

- Playing video and sound. A command such as `mpv film.mp4` does that today.
- The old formats doc, xls and ppt; the card says so. They would need LibreOffice to run in the background for seconds.
- The exact layout of office documents. Their words and tables are shown.

## Approach

Readers give the same pages as in step 28, with a part number added. A PDF library inside the editor (pypdfium2, PyMuPDF) was the other way: faster by some milliseconds, but a fault in it would end the editor with unsaved work.
