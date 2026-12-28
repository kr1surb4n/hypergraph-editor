# Relations between two canvases (step 34) — design

**In one sentence:** you click a card, press R, go anywhere else, click another card, press R and type the word; both canvases show the half they have.

**From the approved plan:** "Each canvas shows the half it has: the arrow ends in a small tag, `→ implements · design/plan.md`. A click on the tag goes there." "It is saved once, in the nearest folder that both canvases lie in. … When the two canvases share no folder you can write in, it is saved in your home folder."

## How it is used

1. Choose a card and press **R**, or right-click it → *Relate with something on another canvas…*. The line at the bottom says what is waiting.
2. Go there: through a folder, a link or a portal, or in another window that is open.
3. Choose the other card (or several) and press **R**. Type the word. Inside an open portal: right-click the thing → *Relate “app.py” with this…*.

**Esc** stops waiting, in every window. It also ends by itself after half an hour.

**Different from the approved text:** the second click does not open the dialog by itself, R does. Otherwise a double-click to enter a folder, or a click in a window you only wanted to look at, would be taken for the answer.

## The tag

- `→ implements · design/plan.md` when the subject is here, `← implements · src/app.py` when it is there.
- It finds a free place near its card and cannot be dragged.
- A click goes there and chooses the other thing. Right-click: go there, change the words, turn around, remove. This works from both sides, and Ctrl+Z takes it back.
- When both things are visible here (one as a link), the relation is an ordinary arrow.
- Ordinary relations from a folder above show their half in the same way, when the other end lies on another canvas.

## What is stored

In `.canvas/hypergraph.json` of the shared folder: one relation, and for each end on another canvas a thing `far:…` with `canvas` and `element`. The canvas of the shared folder carries them along unseen.

## Approach

| Way | For | Against |
|---|---|---|
| **A far thing in the library of the shared folder (chosen)** | stored once; found by both; needs no card anywhere | the shared folder's canvas must not lose what it does not show |
| Hidden link cards on the shared canvas | no new idea | they would turn up in *Show hidden*, in lists and in groups |
| A half on each side | each canvas is complete | the halves drift apart; rejected in the plan |

What waits is kept in one small file in the user's runtime folder, because another window is another program.

## Rules

- **Names follow:** when a file is renamed or a note gets new words while its canvas is open, the far thing is told.
- **Taking a card away** on one canvas hides the relation there. The tag on the other side stays, and says so when it is clicked. Undo brings everything back. Only on the canvas of the folder that keeps the relation does it go with its card, like every relation there.
- **No pipes** between canvases yet: `|` is refused with the reason. **No relations about relations** across canvases.
- **Not in the graph, the list and the table** yet; the *Relations* list has them.
- The library checks that nobody changed the relation in the meantime before anything is taken back.
