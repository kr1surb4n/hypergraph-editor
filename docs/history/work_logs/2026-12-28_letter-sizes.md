# Letter sizes (step 20) — 2026-12-28

**Asked:** "can we make the content not resizable automatically, instead make it through context menu somehow, would it be better if we would have two universal key sequence for: font - & font +".

**Design:** `docs/design/slices/2026-12-28-letter-sizes-design.md`. Tests were written first and seen failing.

**Good to know:** DearPyGUI has no name for the key with = and + on it; its number is 602 (`mvKey_Plus` is wrong). Keyboards that have + on another key, such as German ones, need the number pad or the menu.

## Summary

**Yes, two universal keys are better, and step 20 is built that way.** Try it: select a card and press **Ctrl +** or **Ctrl −**. **Ctrl 0** goes back to normal.

- **Contents no longer resize by themselves.** A bigger card now shows more text in the same letters.
- **The keys work on everything you selected**, also on several things at once. One Ctrl+Z takes it back.
- **The right-click menu has the same** under *Letters*.
- **Titles follow the height of the card.** A long title ends with `…` until you make the card wider.

**What the keys change:**

| Selected | What gets bigger or smaller |
|---|---|
| Note, command, or a card that shows text | its contents |
| Card with only a name or a picture; group | the name |
| Open portal | everything inside it |

Arrows, closed portals, lists and tables have no letter size of their own; the line at the bottom says so.

**One choice of mine:** above contents, the title grows more slowly than the card. A card four times as high gets a title twice as big. Otherwise a tall card would lose a third of its space to the title.

**You will notice:** cards you once made big to get big letters now show normal letters. Select them and press Ctrl + a few times.

All 851 tests pass, 13 of them new. Everything is committed, and the guide has new pictures.

2 of 32 steps done. Next is step 21: links to other canvases, click to follow, right-click for a new window.

Next: say "start step 21".
