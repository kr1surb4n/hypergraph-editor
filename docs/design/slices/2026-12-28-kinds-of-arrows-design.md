# Your own kinds of arrows (step 35) — design

**In one sentence:** you say once how "implements" looks and what it does, and every arrow with that word follows.

**From the approved plan:** a kind of relation is "defined by you: its word, line, colour, arrowhead, the roles of its ends, and a filter that can come with it".

## How it is used

- Right-click an arrow → *Kind of arrow…*. Or right-click empty canvas → *Kinds of arrows…* → *New kind…*.
- The dialog has the word, line, arrowhead, colour, roles and filter, and draws a sample.
- *Remove this kind* gives the arrows their usual look back. The relations stay. Ctrl+Z works for all of it.

## Rules

- **The word decides.** Capitals and extra spaces do not matter. Nothing is written on the single relation, so arrows that are there already change at once, also on other canvases and in other windows.
- **Where it holds:** in this folder and all folders below it, or everywhere (kept in the home folder). The nearest folder wins. A kind is changed where it is kept.
- **The word of a kind cannot be changed**, because relations on other canvases say it too. Make a new kind instead.
- **Line:** solid, dashed, dotted, thick. **Arrowhead:** filled, open, hollow, diamond, none.
- **Roles**, with commas: `whole, part`. The first is the subject's, the last holds for all ends that follow. They stand beside the line where there is room, and always in the menu of the arrow.
- **Filter:** the arrow becomes a pipe. The command stands on the arrow behind the word (`sorted | sort`), because nothing may run that cannot be seen. It runs only on *Run*. `|` alone passes everything on.
- What a program said stays words: such an arrow gets the look and never the filter. A relation to another canvas gets the look and sends nothing.
- When a filter changes, what repeats stops, as when the words of a pipe change.

## What is stored

In `.canvas/hypergraph.json`: a section `kinds`, one line for each. Older versions of the program leave it alone.

## Approaches

- **By word (chosen):** nothing to assign, old arrows count at once.
- An id on every relation: a kind could be renamed, but every arrow would have to be told its kind.
- A field for the look on each arrow: no kinds at all, and the filter would be copied everywhere.
