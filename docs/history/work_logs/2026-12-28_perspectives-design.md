# Design and plan: perspectives of a project — 2026-12-28

**Asked:** eight points after using the app; "before you start making changes, show me the design and plan of work for approval".

**Second message:** the project has two parts, an editor and a hypergraph library; revise the plan.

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

## Summary of the second version

**Answer the two questions at the end, and I start with step 19.** The documentation now says that the project has two parts, in `docs/PROJECT.md` and in short in `README.md`. The plan is rewritten to match. The app itself is unchanged.

## The design

- **First part, the editor:** it shows and changes things. It holds places, looks and your views.
- **Second part, the hypergraph library:** it holds and connects things. Only the library holds hypergraphs and talks to databases. It never needs the editor, so other people can build their own applications on it.
- **Cards:** a card shows one thing in many ways. Anything a card shows can be joined, and a file, a group or a relation can itself join many things.
- **Arrows:** the ones you draw stay visible. Connections the program finds inside files stay hidden. This corrects my first plan, which removed all arrows.
- **Files stay the truth.** Git and your other programs keep working.

## Relations between two canvases

**Yes, it is possible.** Today you must first bring the other thing over with *Use on this canvas*. After step 29:

1. Click a card, press R, and choose *With something on another canvas*.
2. Go to the other canvas, click the other thing and type the word.
3. Each canvas shows its half of the arrow, ending in a small tag such as `→ implements · design/plan.md`. Click the tag to go there.

The relation is saved once, in the nearest folder that contains both canvases, so there are no two copies to drift apart.

## The plan

- **A. Comfort (19–22):** *Browse* works; titles and contents sized separately; links to canvases; Unix links shown, followed and made.
- **B. Every file (23–27):** many more file types; a text editor, plain and coloured; rich notes on the card.
- **C. Your own world (28–32):** the library begins; relations between canvases; your own kinds of arrows; functions attached to them; your own saved views.
- **D. Software (33–41):** lists in lists for HTML, YAML and code; four windows on one web page with the browser following; UML that changes the code; documents and tests joined to their code.
- **E. For everybody (42–45):** analysis with today's libraries (HyperNetX, XGI); databases, SQLite first; the 3D view; a small library with examples and a tutorial for people who build their own applications.

Steps 14 and 18 took me 10 to 20 minutes each. At that pace, these 27 steps are 5 to 9 hours of my work. Several are bigger than those two, so expect more.

**Still open:** the universal interface is a goal, not yet a design. Step 45 is its first version. The operating system beyond files (programs, devices, settings) has no steps of its own yet.

## What you agree to with a yes

- **Saving:** Ctrl+S in the text editor, Enter in lists and diagrams.
- **Locks:** editing text needs no unlocking. Deleting, moving and renaming real files stay locked.
- **New libraries:** tree-sitter, which finds the pieces in files, and Pygments, which colours code. HyperNetX and XGI are optional.

## Two questions

1. **When you delete a box in a diagram, should it vanish only from that view?** I suggest yes, with *Delete from the project…* as a separate action that asks first.
2. **When may a function on a relation run?** I suggest: when you choose *Run*, and also by itself when something it joins changes, but only after you allowed it in that window.

The full design is in `/home/kris/00___Castle/70__WorkShops/hypergraph-v2/docs/design/2026-12-28-perspectives-of-a-project-design.md`.

Sources for today's libraries: [HIF, the shared format](https://arxiv.org/html/2507.11520v1), [HyperNetX](https://ar5iv.labs.arxiv.org/html/2310.11626), [hypergraphx, which also describes XGI](https://www.arxiv.org/pdf/2303.15356).

Do you approve this plan, so that I start changing the app in hypergraph-v2 with step 19 (*Browse*)?

**Third message:** the browser setup was only an example; arrows are Unix pipes with filters; cards and canvases must take the output of the library.

## Summary of the third version

**Say yes and I start with step 19.** The documents and the plan are updated with all five points. The app itself is unchanged.

## Your points

1. **"Four windows with the browser following"** meant four editor windows showing one page's HTML, CSS, JS and text, with the web browser updating itself after each change. I had wrongly made your example a task. Now the plan builds what makes such setups possible, and you arrange them when you need them. A small web page is only my test.
2. **Arrows are pipes.** This replaces my "functions on relations".
3. **Deleting a box in a diagram** removes it from that view only. Decided.
4. **When things run:** when you press *Run*, once or continuously. Nothing starts just because you open a canvas.
5. **The library plugs into cards and canvases.** Its answers arrive through the same arrows as any script's output.

## Programming by drawing

```
┌──────────┐    | grep error    ┌──────────┐
│ log.sh   │ ─────────────────▶ │ sort     │
└──────────┘                    └──────────┘
```

- **You are right, no handles are needed.** The arrow's tail is standard output and its tip is standard input.
- **To draw a pipe,** relate two cards as today and type `|` instead of a word. `| grep error` puts a filter on the arrow. Arrows with ordinary words send nothing.
- **Several arrows:** each arrow leaving a card gets a full copy. Arrows into one card are mixed line by line.
- **Notes work too:** at the tail a note sends its words, and at the tip it shows what arrives.

I tried splitting, merging, a filter and an endless source in a small script outside the project. All of them worked.

## Plugging in the library

A group or a canvas can also be at the tip of an arrow. Lines that describe things and relations then become cards and arrows there. You keep your own places and looks, and your changes can be sent back through a second arrow.

Any script can write such lines, so this works before the library exists. The library later uses the same plug.

## The plan

- **A. Comfort (19–22):** *Browse*, sizes of titles and contents, links to canvases, Unix links.
- **B. Programming by drawing (23–27):** pipes; filters; continuous runs; numbers, bars and lines for system monitors; the plug for groups and canvases.
- **C. Every file (28–32):** many more file types, a text editor with colours, rich notes.
- **D. The library begins (33–37):** relations between canvases, your own kinds of arrows, your own saved views, and the library plugged into cards.
- **E. Software (38–46):** lists in lists, connected views of the same files, UML that changes the code, documents and tests joined to their code.
- **F. For everybody (47–50):** analysis, databases, the 3D view, and tools for people who build their own applications.

I put pipes before files because scripts, commands and arrows already exist, so little is missing. If you want file editing first, say "files first": B and C can change places.

Steps 14 and 18 took me 10 to 20 minutes each. At that pace, these 32 steps are 5 to 11 hours of my work. Several are bigger, so expect more.

A yes also covers saving with Ctrl+S in the text editor and Enter in lists. Deleting, moving and renaming real files stay locked. Two new libraries are added: tree-sitter, which finds the parts of a file, and Pygments, which colours code.

The full design is in `/home/kris/00___Castle/70__WorkShops/hypergraph-v2/docs/design/2026-12-28-perspectives-of-a-project-design.md`.

Do you approve this plan, so that I start changing the app in hypergraph-v2 with step 19 (*Browse*)?
