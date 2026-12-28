# Numbers, bars and curves (step 26) — design

**In one sentence:** what a card says can be shown as a big number, as bars or as a line over time, and ready-made monitors show how the computer is doing.

**From the approved plan:** "show output as a number, a bar or a line over time: a system monitor on a canvas". "First use: system controls and monitors" (the user).

## What a person does

1. Right-click an empty place → *Add monitor…* → Processor, Memory, Disks, Network or Biggest programs. It starts at once, because the user has just asked for it. After opening the canvas again it waits for *Run*, like everything.
2. For an own command: right-click its card → *Represent as…* → *Big number*, *Bars* or *Line over time*.
3. A note that is the screen of a pipe has the same looks.

## How a number is found in a line

A program needs to know nothing about this: it says lines such as `Memory 5.2/15.6 GB`.

1. A percentage wins, wherever it stands.
2. Otherwise a pair such as `3.2/15.6` or `3 of 15`: the second number is the most there can be.
3. Otherwise the first word that is a number, with its unit (`12 kB/s`, `15Gi`, `0,52`).

What stands before it is its name. Times, dates, versions and names such as `sda1` are no numbers.

| Look | Shows |
|---|---|
| Big number | the last line that has a number |
| Bars | one bar for each name, with its latest number |
| Line over time | the latest 300 numbers of the name that came last |

- The end of the scale is 100 for percentages and the second number of a pair. Otherwise it is the highest number seen, and that is said.
- **Over time:** a program that goes on gives one point for each line. A repeated one gives one point for each run, its last line. This past is kept while the canvas is open and never saved.
- Without a number, and after an error, the card shows its words as before. A meter that hides an error would be worse than none.

## Approach

Three looks for the cards that exist, and one small file that reads numbers. A special kind of card for monitors would have needed its own running, stopping, pipes and saving. A drawing library for curves was not needed: a curve is a few hundred lines.

A command can carry a name now, because `while read …` says little on a monitor. *Rename…* sets it.
