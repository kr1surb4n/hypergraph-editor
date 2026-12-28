# Filters on the arrow, notes and files in pipes (step 24) — design

**In one sentence:** `| grep error` on an arrow lets only that through, a note or a file can be where a flow begins, and a note can be the screen on which it ends.

**From the approved plan:** "put a filter on the arrow; split and merge; use notes as source and as screen". Splitting and merging came with step 23.

## What a person does

- Types `| grep error` instead of `|`, or double-clicks the word of a pipe to change it. Any command that reads and writes works.
- Draws a pipe from a note: its words are sent. From a file: its contents.
- Draws a pipe to a note: what arrives is shown below the note's own words.
- Runs a flow from any card in it, or from the menu of the arrow itself.

## Rules

| | At the tail | At the tip |
|---|---|---|
| Script or command | what it says | what it reads |
| Note | its words, with `${values}` filled in | shows what arrives; its own words stay |
| Note in the middle | passes on what arrives, not its own words | the same |
| Any other file | its contents | refused: a command such as `tee file` writes files |

- A file that is a script is run, not sent. A script that is only linked here runs only where it lives, so it is refused.
- What a note shows is never saved and never becomes part of its words. The latest lines are shown. It goes when the pipe is removed.
- A filter runs like a command that stands right behind its sender: in the folder of the canvas, with the sender's values.
- An arrow with several tips has one filter for all of them.
- When a filter fails and says why, its arrow gets the warning colour and *Whole output…* in its menu shows the reason. `grep` that finds nothing also counts as an error in Unix, but says nothing, so it is not marked.
- Changing the filter while it runs ends the flow, as for a command.

## Approach

Notes, files and screens run through `cat`, so there is one kind of thing in the runner: a program. A special kind for text in memory would have needed its own waiting, stopping and ending.
