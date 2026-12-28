# Continuous flows, and seeing what passes (step 25) — design

**In one sentence:** a flow can run on and on, its arrows say how many lines went through and what the last one was, and everything can be stopped at once.

**From the approved plan:** "run a whole flow continuously, see what passes, stop it".

There already: a program that never ends (`tail -f`) keeps its flow running, *Run every…* on a script repeats its flow, *Stop* on any card ends all of it.

## What is new

1. **On the arrow**, below its word: `19 lines · the last one`. It stays after the end. While the flow runs, the arrow is thicker.
2. ***What passed…*** in the menu of an arrow lists the latest lines. For a filter that failed it shows the reason too.
3. ***Run every…*** is offered on every card and arrow of a flow, also when it has no script in it. One card keeps the time for all.
4. **While something runs, its card shows the newest lines**, not the first ones. An endless program looked frozen before. After a normal end the card shows the beginning, as before.
5. **A repeated flow does not blink:** the last result stays until the new run says something.
6. **The status line counts what runs**, also outside the picture. Right-click an empty place → *Stop everything that runs*.

7. **Lines come at once.** Many programs (`grep`, `sed`, `tr`) collect their output when no terminal is there, so a slow flow seemed dead. They are started through `stdbuf -oL` where that exists. Measured: 3 million lines through `grep` take 0.3 instead of 0.1 seconds.

## Rules

- Only what was handed to a reader counts as passed. Error messages do not pass.
- An arrow says nothing about a run it did not take part in, for example when it was drawn later.
- Nothing about a run is saved, except "every 5 seconds". Nothing starts by itself when a canvas is opened.

## Not in this step

Running again when a file or a note changes. Curves and numbers (26).
