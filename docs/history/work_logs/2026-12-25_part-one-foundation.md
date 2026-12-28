# Part one finished — 2026-12-25

**Asked:** work alone on a copy; separate the first attempt; describe the project and the road; plan in small chunks; finish part one.

**Done**

1. Copied the project to `hypergraph-v2`, removed its remotes, moved the first attempt to `archive/`.
2. Wrote `PROJECT.md`, `ROADMAP.md`, `PLAN_PART_ONE.md` from the older documents.
3. Built a harness that drives the real window with a real mouse on a hidden screen.
4. Finished slices A–D; see `PROJECT_STATE.md`.
5. Split the 1300-line adapter: everything but three thin files works, and is tested, without a window.

**Found by the window tests and pictures, not by the older tests**

- Dialogs opened without keyboard focus, so typing was lost.
- A new portal covered other cards; so did files that appeared later.
- Menus were cut off at the right edge, and disabled entries looked clickable.

**Measured:** 1,500 previews draw in 18 ms per redraw (display list only, without the painter).

**Decisions** are in the table in `PLAN_PART_ONE.md`.

## Summary, 2026-12-25 06:46: Hypergraph part one finished in hypergraph-v2

Open it:

```bash
cd /home/kris/00___Castle/70__WorkShops/hypergraph-v2 && ./tasks.sh run ~/some/folder
```

**Part one is finished.** It lives in its own repository, `hypergraph-v2`, on branch `part-one`. Your original folder is unchanged, and nothing was pushed.

**What you can do now**
1. **Arrange:** move, resize, hide, group and fold cards, with undo and redo. Your own files are never changed.
2. **Move around:** double-click a folder to enter it, or open it as a portal and see its canvas live.
3. **Link:** right-click something inside a portal and choose "Use on this canvas". Links are read-only until you allow editing, and you can make a real copy.
4. **Trust the saving:** a damaged save file is kept aside instead of crashing the app, and a renamed file keeps its place.

**What changed in the project**
- The first attempt is in `archive/first-attempt/`.
- `docs/PROJECT.md` says what is being built and why, `docs/ROADMAP.md` gives every step, and `docs/PLAN_PART_ONE.md` has the chunks, all ticked.
- `docs/USING_IT.md` is a one-page guide with pictures.
- Visual testing is in: the tests drive the real window with a real mouse on a hidden screen. All 463 tests pass in about 11 seconds.

**Known limits**
- New files on disk appear only after you press F5.
- A link breaks if its original is renamed. It is then marked "Source not found".
- One window test once failed to open its hidden screen. I could not make it happen again, so the cause is unknown.

**Two decisions for part two (no rush)**
- Should named relations also load from parent folders?
- Which deliberately awkward gesture should allow moving or deleting real files?

Next: run the command above on a folder you know, and double-click a subfolder.
