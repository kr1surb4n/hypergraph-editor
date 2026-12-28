# Typed commands, input, values in names (step 18) — design

**In one sentence:** a card can hold a command such as `df -h`, a running program can be sent a line of text, and `${name}` works in names and portal targets.

It builds on `2026-12-28-live-cards-design.md` and rule 11 (nothing runs by itself).

## Approaches

| Question | Chosen | Not chosen |
|---|---|---|
| Where does a command live? | a card of its own kind; the words are saved with the canvas | a note that can be run: every note would be one slip away from running |
| How do values reach a command? | as `$name`, through the environment, as in scripts | put into the text first: a value with `;` in it would become a command |
| How is a program answered? | one line at a time, through a dialog | a full terminal inside a card: much bigger, and other programs do it well |

## Typed commands

- Right-click an empty place → *Add command…*. The card shows the command, and below it what it said last.
- It runs with bash (or sh) in the folder of the canvas, when somebody chooses *Run*. *Run every…*, *Stop* and *Whole output…* work as for scripts.
- Output belongs to exactly these words. When the command is edited, here or in another window, the old run is stopped, its output goes, and repeating ends until *Run* is chosen again.
- When the card is removed, its program is stopped.

## Input

- While a program runs: *Send a line…* and *End the input*; a double-click on the card does the first. What was sent is shown in the output.
- A program that repeats gets no input, because nobody may be there to answer it.
- It is no terminal: programs that need one (`htop`, `vim`, password questions) do not work.

## Values in names and portal targets

- `${name}` is filled in where the name of a group or portal is shown, and in portal targets. What was typed stays as it was.
- The name of a group also knows the group's own values.
- The real names of files and folders are never changed or filled in.
- When a folder is renamed or moved in the app, a portal with a value in its target follows it; the value in the target is then replaced by the plain path.
- `~` at the beginning of a portal target means the home folder.
