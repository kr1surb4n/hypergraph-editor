# Seeing what is in a file (step 28) — design

**In one sentence:** *Preview* shows every file in the way that fits it, and the bytes when nothing else does.

**From the approved plan:** "see coloured code, Markdown, CSV, SVG, fonts, archives, and bytes of everything unknown".

| File | Preview |
|---|---|
| source code, JSON, YAML, HTML… (what Pygments knows) | coloured, with letters of equal width |
| Markdown | headings, lists, tables, links, quotes, coloured code |
| CSV, TSV | a table; the sign between the columns is found out |
| pictures, SVG | the whole picture (*Image* still fills the card) |
| fonts | a sample |
| zip, tar and everything built on them | names and sizes; nothing is unpacked |
| one packed file, such as `log.gz` | what is in it |
| other text | the words |
| everything else | the bytes, as numbers and letters |

Two new looks: **Bytes** for every file, and **Source text** for Markdown, CSV and SVG, whose preview is not their text.

## Rules

- **What a file is, its content decides** where that is possible. A `.txt` full of zeros is shown as bytes.
- **Only the beginning is read:** 16 KB of text, 300 names of an archive. "… goes on" says so.
- **The window stays quick.** Reading an archive ends after a quarter of a second. When many previews are new, those that take too long appear one after another.
- **Files are data.** Nothing from them is run, unpacked to the disk or fetched from the net.
- Letters that are not UTF-8 are read as Western European, and that is said.
- Pipes, devices and other things that are no ordinary files are not opened, because reading them may wait forever.

## Approach

A file is read into a *page*: rows of coloured words, tables, bytes. Laying out a page and drawing it know nothing about files. The next steps (editor, coloured editing, rich notes) can use the same pages.

New dependencies: **Pygments** (colours, pure Python, was here already for the tests) and **resvg-py** (SVG, one small file without system libraries). CairoSVG would need Cairo in the system. If resvg is missing, everything else works.
