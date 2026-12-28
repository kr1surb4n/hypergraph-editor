# Pipes between cards (step 23) — design

**In one sentence:** an arrow with the word `|` sends what the card at its tail says to the card at its tip, and *Run* on any of them runs them all.

**From the approved plan:** "connect two script or command cards with a pipe and run them together". The tail is standard output, the tip is standard input; no handles.

## What a person does

1. Chooses two script or command cards, the sender first, presses R and types `|` (or clicks it; it is offered first).
2. Right-click any of them → *Run 2 connected cards*. Each card shows what it said.
3. *Stop* on any of them ends all.

## Approaches

| | Way | Result |
|---|---|---|
| chosen | The program carries the bytes from card to card, one helper thread for each sender | every card shows what passed through it; copies to several readers are possible |
| – | Let the shell run `A \| B` as one command | only the end would be seen, and each card has its own folder and values |
| – | Carry them in the window's own loop | a fast flow would be as slow as the picture |

## Rules

- Chains, one sender with several readers (each gets everything) and several senders to one reader (whole lines, as they come) work already, because the carrying needs no more for them.
- A slow reader makes its sender wait. A sender whose readers have all ended is ended too, as in Unix. Its card says *ended with its reader*, which is no error.
- Error messages stay on the card that made them.
- A card that is fed by an arrow takes no typed lines. The first card of a flow does.
- *Run every…* on one card repeats the whole flow. When a command or an arrow in it changes, it is not repeated any more, because somebody pressed *Run* for the old one.
- If one card cannot be started, none stays running.
- Refused with the reason: circles (the cards in them are named), a card that is no script or command, and a filter on the arrow.
- An arrow from a folder above counts when it is shown here: what you see is what runs. Hiding a card or an arrow does not disconnect it.
- Pipes have their own colour, so that they are not taken for ordinary relations.

## Not in this step

Filters on the arrow, notes and text files at the ends (24). Seeing on the arrow what passes (25).
