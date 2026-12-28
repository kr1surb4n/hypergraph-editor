# Unix links (step 22) — 2026-12-28

**Asked:** "start step 22".

**Design:** `docs/design/slices/2026-12-28-unix-links-design.md`. A Unix link is the card of a file or folder with `leads_to`, read from the disk and never saved. Tests were written before the code. `test_a_long_menu` now scrolls before it unlocks, because the menu has one entry more.

## Summary

**Step 22 is done: Unix links now show on the canvas.** Try it: right-click any file → **Make Unix link…**, press Enter, then double-click the new card.

- **See them:** a link looks like the file or folder it leads to, with a line such as `→ docs/plan.md` below its name. Previews work through it.
- **Follow them:** double-clicking a link to a folder enters it. Double-clicking a link to a file opens the canvas where the original lies and selects it.
- **Make them:** from a card's menu, or right-click an empty place → **Add Unix link…** and type what it should lead to. Ctrl+Z takes it back.
- **Broken links** stay on the canvas in orange and say "Cannot be reached". They work again when the file returns.
- **Your files are safe:** renaming, moving or trashing a link needs *Unlock for changes*, and only the link changes, never what it leads to.

Two limits:

- If you rename a file, Unix links to it are not corrected.
- A link written relative to its folder, such as `../notes`, can't be moved to another folder, because it would lead somewhere else from there. The app refuses and says why.

The menu of a script inside a group is now slightly taller than a small window, so *Unlock for changes* can need a scroll there.

All 891 tests pass, 22 of them new, and everything is committed.

4 of 32 steps done. Next is step 23, the first of programming by drawing: connect two script or command cards with a pipe and run them together.

Next: say "start step 23".
