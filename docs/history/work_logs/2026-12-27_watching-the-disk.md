# Watching the disk — 2026-12-27

**Asked:** step 10.

**Done**

1. Design: `docs/design/slices/2026-12-27-watching-the-disk-design.md`.
2. `watch.py` compares two looks at a folder, twice a second. No new package.
3. Changes are taken over into the open canvas, so undo, selection and view survive. Undo no longer assumes that the files are the same as when the step was made.
4. Portals, links, relations from above, and another program writing this canvas are followed too.
5. Matching files with saved cards uses a lookup now; it compared every file with every card before.
