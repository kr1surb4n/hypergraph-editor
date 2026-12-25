# Where it stands — 2026-12-25

**Part one (the foundation, slices A–D) is finished.** You can arrange, inspect, link, look into and group everything in a folder. Files are never changed.

| Works | Proven by |
|---|---|
| Move, resize, delete, hide, undo, redo | `test_scene_commands.py`, `test_canvas_window.py` |
| Six ways to show a card; text scales and stays inside | `test_drawing.py` |
| Safe saving: damaged, foreign and unwritable save files; renamed and vanished files | `test_safe_saving.py`, `test_session.py` |
| Portals: enter, come back, look inside, nested, loops stopped | `test_session.py`, `test_portal_window.py` |
| Links, read-only until allowed, real copies | `test_links.py`, `test_links_window.py` |
| Text grows with its box; names stay readable when zoomed out | `test_drawing.py` |
| Levels: which card lies on top | `test_levels.py`, `test_canvas_window.py` |
| Groups | `test_scene_layout.py`, `test_canvas_window.py` |
| User files untouched | `test_house_rules.py` |

What is still missing: `docs/FEATURES.md`.

## Known limits

- New files on disk appear after *Reload* (F5), not by themselves (step 10).
- A link does not follow an original that was renamed; it is marked "Source not found".
- A group's title can be hidden behind cards that sit right above the group; raise the group (`]`) to see it.
- Undo is per canvas and ends when you leave it.
- Tests: once, on 2026-12-25, a window test could not open its hidden screen ("Failed to open display"). It did not happen again in 280 repeated starts, so the cause is not known. Screens now start one at a time and never reset themselves.

The first attempt is in `archive/first-attempt/`; nothing depends on it.
