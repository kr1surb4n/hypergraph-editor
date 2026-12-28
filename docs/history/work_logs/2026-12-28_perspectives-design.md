# Design and plan: perspectives of a project — 2026-12-28

**Asked:** eight points after using the app; "before you start making changes, show me the design and plan of work for approval".

**Done:** read the code, tried three things outside the project (Browse, typing, parsing), wrote the design. No program code changed.

## Summary

**Answer the two questions at the end, and I start with step 19.** The app is unchanged so far. I only wrote the design and plan.

## The idea

- **Files stay the truth.** The program reads them into small **pieces**: an HTML element, a CSS rule, a function, a paragraph. Each piece knows its exact place in its file.
- **A card is a hyperedge.** It joins any number of pieces or other cards.
- **A window is a perspective.** It shows some of the pieces in one form: page text, CSS, nested list or UML.
- **An edit changes only its own letters in the files.** The other windows and the browser follow. One Ctrl+Z takes it back, even across several files.
- **The hypergraph stays hidden.** The canvas loses its arrows, and a 3D view replaces the flat graph. It is the only place that shows everything.

## The plan

**Comfort**
- 19: *Browse* works. I found the cause: the question window takes every click, including those meant for the file browser.
- 20: A taller card gets a bigger title, and a wider one shows more of it before the `…`. The contents keep their own letter size, which you change with Ctrl+wheel.
- 21: Links to other canvases: click to follow, right-click for a new window.
- 22: A canvas without arrows. You ask a card for its relations.

**Files**
- 23–24: Many more file types: coloured code, Markdown, tables, SVG, PDF, video pictures, sound, office files. Unknown files show their bytes.
- 25–26: A text editor, first plain, then with coloured code.
- 27: Rich notes, written directly on the card.

**The hidden hypergraph**
- 28: Pieces, and cards as hyperedges.
- 29–30: HTML, YAML and JSON as lists in lists. You copy only the rows you choose, with their indentation. HTML attributes get suggestions.
- 31: The same for source code, moving blocks as in Scratch.
- 32–33: HTML, CSS, JS and "only the text" in four windows, with the browser following. You can rename a class everywhere at once.

**Whole projects**
- 34–35: UML that follows the code, then UML that changes the code. Python classes come first.
- 36: Documents, tests and fixtures joined to their code.
- 37: The 3D view.

Steps 14 and 18 took me 10 to 20 minutes each. At that pace these 19 steps are 3 to 6 hours of my work. The editor (25), pieces (28) and UML editing (35) are bigger than anything so far, so expect more.

## What you agree to with a yes

- **Saving:** Ctrl+S in the text editor, Enter in lists and diagrams.
- **Locks:** editing text needs no unlocking. Deleting, moving and renaming real files stay locked.
- **New libraries:** tree-sitter, which finds the pieces, and Pygments, which colours code.

## Two questions

1. **Is this what you mean by "cards are hyperedges"?** A file card joins the pieces inside it, a group joins its members, and a relation joins its ends.
2. **What should deleting a box in the UML do?** I suggest it disappears only from that view. *Delete from the project…* would be a separate action that lists the files it changes and asks first.

The full design, with the other ways I considered and the hard parts, is in `/home/kris/00___Castle/70__WorkShops/hypergraph-v2/docs/design/2026-12-28-perspectives-of-a-project-design.md`.

Do you approve this plan, so that I start changing the app in hypergraph-v2 with step 19 (*Browse*)?
