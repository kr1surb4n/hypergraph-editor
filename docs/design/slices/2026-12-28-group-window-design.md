# A group in its own window (rest of step 17) — design

**In one sentence:** right-click a group → *Open in new window*, and that window shows only what is inside the group.

## Approaches

| | Way | Result |
|---|---|---|
| chosen | The window shows part of the same canvas | nothing new to save; both windows share changes as since step 15 |
| – | Give the group a canvas file of its own | cards would exist twice, or relations across the edge would break |

## Rules

- Only the cards in the group are shown, and the relations whose ends are all inside. Lists, graph and HIF export follow the same rule.
- What is made in this window joins the group, in the same undo step.
- Folding or hiding the group outside changes nothing in its window.
- *Enter* does the same in the window you are in. The group is a step on the trail at the top, and going back keeps undo.
- Grouping cards here makes a group inside the group. On the canvas, grouping stays as it was.
- When the group goes away, the window shows what was around it and says so.
- Which group a window shows is never saved.
