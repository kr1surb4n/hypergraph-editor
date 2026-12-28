# Your own views (step 36) — design

**In one sentence:** you choose what a window shows and how, give it a name, and open any folder that way.

**From the approved plan:** "arrange a window the way you like, choose *Save as view*, give it a name. The view can be opened on any folder it fits." And "with choices: which kinds of things, which relations to follow, what each row or card says, colours, letter sizes."

## How it is used

- **V**, or *Views* in the bar: a list. A click uses a view, *Everything* leaves it, *New view of what is shown…* makes one, *Change “…”…* changes the one in use.
- The dialog begins with what the window shows now: form, sorting, choices. *Try* uses it without saving.
- Right-click a folder, portal or group → *Open with a view…* opens a new window.
- `--view NAME` does the same on the command line.

## What a view says

- **Form:** canvas, graph, list or table, and how the table is sorted.
- **Things:** which kinds, each with its own colour when wanted. **Names:** patterns with commas, `*.py, plan`. Without `*` or `?` a part of the name is enough. Notes and commands are searched in all their words.
- **Relations:** the same patterns for the words on them. In the graph only things with such a relation are left.
- **Columns** of the list and the table, and the size of their letters.

## Rules

- **A view changes what a window shows and nothing else.** No card is moved, hidden or saved differently. Other windows, portals, links and pipes do not notice it.
- A group shows when it fits, or when something in it does. If groups are not shown, what is inside a folded one is.
- A relation shows when it fits and all its ends show.
- The line at the bottom always names the view and says how many things it leaves out. What was just made and does not fit is mentioned there.
- When another window changes the view in use, this one follows. When it is removed or undone, the window keeps showing the same without a name.
- Places are free or taken as on the whole canvas, so a new card never lands on one that the view leaves out.
- The view stays while you go to other folders in the same window. Each view has its own zoom.
- **Kept** everywhere (in the home folder, the usual choice) or in this folder and below. The nearest one with a name wins. Ctrl+Z takes back saving and removing.

## What is stored

`.canvas/views.json`, beside the canvas and not in it, because views belong to the editor and to no single canvas. Fields that this version does not know stay. A damaged file is never written over.

## Not in this step

What cards say on the canvas (each card already has its own look), and views written in Python.

## Approaches

- **A filter that drawing, clicking and rows all ask (chosen):** what you see is what you hit, with one place to get it right.
- Hiding the cards that do not fit: simple, but it would change the canvas for every window.
- Making a new canvas from the cards that fit: two copies that drift apart.
