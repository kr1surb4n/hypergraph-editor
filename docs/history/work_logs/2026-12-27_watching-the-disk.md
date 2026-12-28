# Watching the disk — 2026-12-27

**Asked:** step 10.

**Done**

1. Design: `docs/design/slices/2026-12-27-watching-the-disk-design.md`.
2. `watch.py` compares two looks at a folder, twice a second. No new package.
3. Changes are taken over into the open canvas, so undo, selection and view survive. Undo no longer assumes that the files are the same as when the step was made.
4. Portals, links, relations from above, and another program writing this canvas are followed too.
5. Matching files with saved cards uses a lookup now; it compared every file with every card before.

## Summary, 2026-12-27 23:39: Hypergraph: step 10, watching the disk, is built

Step 10 is done: the canvas follows your files by itself. Try it:

1. cd /home/kris/00___Castle/70__WorkShops/hypergraph-v2 && ./tasks.sh run ~/some/folder
2. In another terminal: touch ~/some/folder/hello.txt
3. Watch the canvas. The card appears within about a second, and the bottom line says "New here: hello.txt".

What works now:
- New files appear below everything else. Press Home to see them.
- A file that vanishes leaves the canvas. If it comes back, it gets its old place and relations again.
- A file renamed by another program keeps its place, group and relations.
- Edited files show their new contents. Open portals and links follow their folders too.
- Your undo, selection and view stay as they are.

Good to know:
- An unlocked file that vanishes or is renamed by another program gets locked again.
- If another program changes the saved canvas itself, a message tells you. The two versions are not merged yet.
- A file renamed and edited within the same half second counts as one gone and one new.
- Big folders stay quick: with 3,000 files, one look takes about 4 thousandths of a second.

All 599 tests pass, and it is committed as 53e4efd. 36 of 70 features work. Part two of the plan (steps 8 to 10) is finished.

Before part three, I recommend the small things you will miss every day: selecting with a rectangle, taking one card out of a group, an "Open folder" button, and searching for a card by name.

Next: say "do the small things" and I start with those four. Or say "start step 11" for the graph view.
