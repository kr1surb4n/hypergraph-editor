# The corner square — 2026-12-28

**Asked:** "can you auto resize that down right corner square? make it 2px wider so that we have an easy grab".

The seen square was measured on the canvas, the grab area on the screen. Now both are measured on the screen (`hittest.py`: `RESIZE_SQUARE_PX`, `RESIZE_HANDLE_PX`, `fit_corner`).

## Summary

**The corner square now stays the same size on screen at every zoom, and it is 2 px wider (10 px).** Try it: select a card, zoom out, and drag the square.

- **Before,** the square shrank when you zoomed out, so it was hard to see and hit.
- **The area you can grab** is bigger than the square you see. It also grew by 2 px, to 18 px.
- **On cards that are tiny on screen,** the square and its grab area take at most a third of the card, so you can still drag the card itself.

I read "auto resize" as "stay equally big at every zoom". If you meant something else, tell me.

All 855 tests pass, 4 of them new, and it is committed.

Next: say "start step 21" (links to other canvases).
