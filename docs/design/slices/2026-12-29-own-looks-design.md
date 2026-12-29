# Looks of your own (step 61)

**Goal:** any command can be a look of a file or folder card. It gets the name, the path and the contents, and its answer is what the card shows.

- *Represent as…* → *New look…* asks for four lines: `name`, `command`, `fits` (such as `*.csv *.tsv`) and `answer` (an ending such as `md` or `csv`; empty means that it is found out).
- The command runs in the folder of the card. `$FILE` (and `$1`) is the path, `$NAME` the name, and the contents come in on the standard input.
- The answer may be words, a picture (PNG, JPEG, GIF, WebP, SVG), an HTML page, a PDF, or whatever its ending says. The card shows it as it would show such a file, so scrolling, colours and tables work.
- **Nothing runs by itself.** Choosing the look runs it, and from then on it runs again when the file changes, until the canvas is left. A canvas that is opened shows the last answers, which are kept in the cache folder of the user. Without one it shows the command and waits for *Run this look*. So the canvas of somebody else cannot run anything.
- A command has 60 seconds, 4 GB of memory and 50 MB for its answer.
- The looks are kept in `~/.config/hypergraph/looks.json`, for all folders. A card carries a copy, so a canvas can be given away together with its looks.
