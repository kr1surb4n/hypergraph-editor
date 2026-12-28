# Pieces of files, and patches (step 38)

Design: `docs/design/slices/2026-12-28-pieces-and-patches-design.md`.

**Done:** `texts.py`, `languages.py`, `pieces.py`, `marks.py` and `patches.py` in the library, and the command `hypergraph pieces FILE`. Reading and writing text exactly moved there from the editor's `text_files.py`; the editor's saved steps are now built on the same `Change`.

**Found with real files:** a page in which nothing is closed had no pieces; now each first tag stands for its element. CSS inside `<style>` stood before the attributes. In HTML 17 % of the marked pieces fitted several places, because cells in tables are often the same; a mark now also remembers what stands beside the piece.

**Checks:** about 13,500 files from `/usr` and `.venv` taken apart: places inside each other and in order. About 13,700 marked pieces looked for after another piece was copied or removed: 99.6 % right. `session.py` (1674 pieces) takes 0.03 seconds. The slowest search took 0.7 seconds, in a big JSON file with many equal items.

## Summary

**Step 38 is done: the program now knows of what parts a file consists, and can change exactly one part.** This works inside, so the window looks the same as before.

You can try one thing. In a command card, type `hypergraph pieces` and the name of a file, for example `hypergraph pieces app.py`. It lists the classes, functions, elements or paragraphs in the file, each with its line.

What works now, ready for the next steps:

- **Taking files apart:** HTML, CSS, JavaScript, Python, JSON, YAML, Markdown and plain text. Broken files work too, and it says which lines it does not understand.
- **Finding a part again** after the file was edited, also when the part was moved or renamed. When several fit equally well, it gives all of them, so that the program can ask you.
- **Changing several files as one step:** all are written or none, and one step takes it back. Everything else in the files stays exactly as it was.
- **Somebody else changed the file meanwhile:** then nothing is written.

How I checked it:

- About 13,500 real files from this computer were taken apart without a crash.
- I marked about 13,700 parts in such files, changed something else in the file, and looked for the part again. 99.6% were found in the right place. For most of the others the answer was "several fit". One answer was wrong, in a file that my test had broken.
- All 1465 tests pass, some of them in the real window.

Things to know:

- I installed tree-sitter and its six language packages, as in the plan you approved. They are only in this project's own `.venv` and take 4 MB.
- Very new CSS is not always understood completely: 32 of 165 real CSS files had such lines. Their other parts still work.

Everything is committed. 20 of 32 steps done. Step 39 is one you will see: HTML, YAML and JSON open as lists in lists, and you can copy only the rows you choose.

Next: say "start step 39".
