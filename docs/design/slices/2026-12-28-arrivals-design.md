# Lines become cards and relations (step 27) — design

**In one sentence:** a group or a portal at the tip of a pipe turns the lines that arrive into cards and relations, and keeps them up to date.

**From the approved plan:** "plug a program into a group or canvas, so that its lines become cards and relations". The library (step 33 and later) will use the same plug.

## What a person does

1. Right-click a script or a command → *Turn its lines into cards*. An empty group appears beside it, already connected.
2. *Run*. The cards arrive in the group.

An existing group works too: draw a pipe to it. A pipe to a **portal** puts the cards on the canvas behind it.

## What a line can say

| Line | Becomes |
|---|---|
| `Ann` | a card |
| `Ann⇥knows⇥Bob` (tabs between) | a relation, and both cards |
| `{"node": "ann", "attrs": {"name": "Ann", "text": "…"}}` | a card with a name and words |
| `{"edge": 1, "attrs": {"name": "knows"}}` | the name of a relation |
| `{"edge": 1, "node": "ann", "direction": "tail"}` | Ann takes part in it, as its subject |
| any of the three with `"gone": true` | it is gone |
| a whole HIF document in one line | everything in it |

## Rules

- **The same thing keeps its card.** Place, size, look and letters are the user's and stay. Name, words and ends follow the program.
- **Gone is marked, not removed.** After a run in which everything ended well, what it did not speak of is marked. After an error or *Stop*, nothing is marked. *Remove what is gone* takes the marked cards away and can be undone.
- **Words of such cards are read-only**, because the next run would overwrite them. *Make it my own* ends that: the program then leaves the card alone.
- **Arrivals are no steps for Ctrl+Z**, like files that come and go. A program that never ends would fill the history.
- **An arrived relation is never a pipe**, whatever its name says. Otherwise a program could put commands on arrows that the next *Run* starts.
- At most 5000 things for each plug. While lines keep coming, the canvas is changed twice a second at most.
- An empty group normally vanishes. One that catches lines stays.
- A group or portal that nothing is sent to **sends** its own content as such lines, just as a note sends its words.

## Not in this step

Sending single changes back while a flow runs (step 37). For now a group sends its content once, when the flow starts.

## Approach

The plug reads lines in the words of HIF and reuses the code of the HIF import. A format of our own would have to be learned by everybody. Plain lines and tabs were added because JSON is tiresome to write in a shell.
