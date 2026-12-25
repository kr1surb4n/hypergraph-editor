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
