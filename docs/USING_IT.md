# Using it

```bash
./tasks.sh run ~/some/folder
```

Arranging cards never changes your files. A real file changes only when you unlock its card and choose to (see *Real files*). Everything you arrange is kept in the hidden folder `.canvas` inside the folder: relations and groups in `hypergraph.json`, everything else in `shell_canvas.json`.

## Mouse

| Do this | To |
|---|---|
| Drag a card | move it (and everything else that is selected) |
| Drag the small square in the corner of a selected card | resize it; the square is equally big at every zoom |
| Drag empty canvas, or the middle button anywhere | move the view |
| Wheel | zoom, or zoom the inside of an open portal |
| Ctrl+click or Shift+click | add a card to the selection, or take it out |
| Shift+drag | select everything a rectangle touches (Ctrl+drag from an empty place adds to the selection) |
| Right-click | menu |
| Click a canvas link | go to that canvas; the trail at the top leads back |
| Double-click | enter a folder or portal, edit a text file, a note or a command, answer a running program, fold or unfold a group, change the word of a relation |

## Keys

| Key | Does |
|---|---|
| Ctrl+Z / Ctrl+Y (or Ctrl+Shift+Z) | undo / redo |
| Ctrl+O | open another folder; *Browse* opens a file browser: click a folder and *OK*, or double-click to look inside |
| Ctrl+F | find a card by its name, or a note by its words; Enter goes to the first one |
| C / G / L / T | show the canvas / the graph / the list / the table |
| Up / Down | choose the next row, in the list and the table |
| R | relate the selected cards |
| Ctrl+G / Ctrl+Shift+G | group the selected cards / take them out of their group, or remove a group's frame |
| Delete | remove notes, portals, links, relations and group frames; on one unlocked file, ask to move it to the trash. Locked files are refused |
| Ctrl + / Ctrl − / Ctrl 0 | bigger letters / smaller letters / the normal size, on everything selected |
| ] / [ | move the selected cards up / down one level |
| Shift+] / Shift+[ | put them on top of everything / below everything |
| PgDn / PgUp | next / previous page, sheet, slide or table of the chosen card |
| Home / F5 / Esc | fit everything / read the folder again / close and deselect |

## Cards

![Cards](pictures/1-cards.png)

Right-click → *Represent as…* shows a file as its name, a preview, a picture or its properties.

**Preview** fits the file:

| File | You see |
|---|---|
| source code, JSON, YAML, HTML… | coloured code |
| Markdown | headings, lists, tables, links |
| CSV, TSV | a table |
| pictures, SVG | the whole picture (*Image* fills the card and cuts the rest) |
| fonts | a sample |
| PDF | a page |
| video | its length and size, and six pictures from it |
| sound | its length, artist and title, and how loud it is |
| Word, Writer | headings, words, lists, tables |
| Excel, Calc | a sheet |
| PowerPoint, Impress | the words of a slide |
| SQLite | the tables and how many rows they have, then each table |
| zip, tar, jar… | the names and sizes in it; nothing is unpacked |
| a packed file such as `log.gz` | what is in it |
| anything unknown | its bytes |

- **Turn pages, sheets, slides and tables:** choose the card and press PgDn or PgUp. The page is remembered.
- Bigger files are read in the background. Until then you see "…".
- PDF needs the program `poppler-utils`, video and sound need `ffmpeg`. The card says so if one is missing.
- The old formats doc, xls and ppt are not shown.
- *Source text* shows Markdown, CSV and SVG as they are written.
- *Bytes* shows any file as numbers and letters.
- You see the beginning of a long file; "… goes on" marks the cut. A bigger card shows more.
*Hide* takes a card away; right-click the empty canvas → *Show hidden* brings it back.

**Titles.** A taller card has a bigger title. A title that does not fit ends with `…`; make the card wider to see all of it. Above contents it grows more slowly, so there is room for them. A name stays readable when you zoom out, as long as its card has room for it.

**Letters.** A bigger card shows more of its contents, in the same letters. To change them, select one or more things and press **Ctrl +** or **Ctrl −**; **Ctrl 0** is the normal size. The right-click menu has the same under *Letters*. On cards that only show a name, and on groups, this sizes the name. On an open portal it sizes everything inside.

**Levels.** Everything starts on level 0; between equals, the newer card lies on top. Move cards with the keys above, the *Up one* and *Down one* buttons, or the menu. The line at the bottom shows the level of the selected card. A group moves up and down with everything in it.

## Writing notes

1. Double-click a note and write, directly on the card. A new note is ready for typing at once.
2. Press **Esc**, or click beside the card. The note is saved. One Ctrl+Z on the canvas takes the whole edit back.

| Type or press | What you get |
|---|---|
| `# ` at the beginning of a line | a heading; `## ` and `### ` are smaller ones |
| `- ` or `1. ` | a list; Enter makes the next item, Enter on an empty item ends the list |
| `- [ ] ` | a box to tick; while you write, a click ticks it |
| `> ` | a quote |
| Ctrl+B, Ctrl+I, Ctrl+K | bold, italic, a link |
| Tab / Shift+Tab in a list | one level in / out |
| Backspace at the beginning of an item or a heading | an ordinary line |
| Ctrl + / Ctrl − / Ctrl 0 | bigger letters / smaller letters / the normal size, for this card |

- The buttons above the canvas do the same, and also ~~strike~~ and `code`.
- Notes are saved as Markdown. Its signs are hidden, and show only where the cursor touches them. A backslash before a sign makes it an ordinary letter: `\*`.
- Each line stays a line, as you typed it.
- A long note scrolls in its card with the wheel.
- When the program ends unexpectedly, your words are there when you open the note again.
- In the list and the table a small window opens instead, because no card is seen there.

## Editing text files

1. Double-click a text file, or right-click → *Edit text*. The text takes the place of the canvas.
2. Change it. Press **Ctrl+S** to save.
3. Press **Esc** to go back to the canvas.

| Keys | What they do |
|---|---|
| arrows, Home, End, PgUp, PgDn | move; with Ctrl by words, or to the beginning and end |
| the same with Shift, dragging, double-click, Ctrl+A | select |
| Ctrl+C / Ctrl+X / Ctrl+V | copy / cut / paste |
| Ctrl+Z / Ctrl+Y | undo / redo, word by word |
| Ctrl+F, then Enter / Shift+Enter | search, then next / previous; F3 works too. A capital letter in the search makes capitals count |
| Ctrl + / Ctrl − / Ctrl 0 | bigger letters / smaller letters / the normal size |

- **Nothing gets lost.** Closing with unsaved words asks first. When the window closes or crashes, the words wait until you open the file again.
- **Ctrl+Z on the canvas** takes back the last save.
- **Another program changed the file?** You see the new text. If you have unsaved words, Ctrl+S asks before it writes over the other text.
- Text files up to 5 MB can be edited. The card needs no unlocking for that.
- Unsaved words are kept in the hidden folder `.canvas/drafts`, and only as long as they are unsaved.

### Code

Code opens in colour and with line numbers. The button *Plain* or *Code* above the text switches; ordinary text and Markdown begin as plain.

| Keys | What they do in code |
|---|---|
| Enter | the new line begins where the last one did, and one step deeper after `(`, `[`, `{`, or after `:` in Python and YAML |
| Tab / Shift+Tab | one step in / out; with several selected lines, all of them |
| Backspace at the beginning of a line | one step out |
| Home | the first letter of the line, then its very beginning |
| a click on a line number | selects the line |

- The step (tabs, or so many spaces) is taken from the file. The line below the text shows it.
- Colours of new words come a moment after you type them. Files up to 1 MB are coloured.

### Nested lists

HTML, CSS, JavaScript, Python, YAML and JSON files also open as rows that fold: right-click the card → *Open as nested list*, or press the button *List* above the text. *Text* leads back.

| Do this | What happens |
|---|---|
| click a row | chooses it with everything in it |
| Ctrl+click | adds a row, or leaves it out |
| Shift+click, Shift+↑ ↓, pulling | chooses up to there |
| `-` or `+` before a row, double-click, ← → | folds and unfolds |
| Ctrl+C | copies what is coloured, moved to the left edge |
| Ctrl+A, Ctrl+F | chooses everything, searches in the rows |

Right-click → *Only this row* leaves out what is in it. When the row around a chosen row is left out, the chosen one moves out by that much.

The list also changes the file. Nothing is written before Ctrl+S, and Ctrl+Z takes each step back.

| Do this | What happens |
|---|---|
| Enter | type in the row; Enter keeps it, Esc does not |
| Ctrl+Enter, Ctrl+Shift+Enter | a new row below, or inside |
| Alt+↑ ↓ | moves the chosen rows up or down |
| Alt+→ ← | moves them into the row above, or out |
| pull chosen rows with the mouse | a line or a frame shows where they go |
| Delete, Ctrl+X, Ctrl+V | takes out, cuts, puts in below |

- **HTML:** type the tag as in the file, `<li class="big">Home`; the closing tag follows by itself. Suggestions stand below: Tab takes the marked one, ↑ ↓ mark another.
- **JSON:** `name: shop` is enough, the quotes are added.
- What would break the file is refused, with the reason in the line at the bottom.
- **Code:** a coloured band goes along everything in a block. `if x` is enough; the rest of an empty block comes by itself. A block moves with its inside and with the comments right above it.
- Rows of several lines, and several statements in one line, are changed as text.

## Pieces of files on one card

- **Make one:** in a nested list, right-click chosen rows → *Show on the canvas*, or *Add to “…”* for a card that is there.
- **Change a piece:** double-click it on the card. Ctrl+S puts it into its file, Ctrl+Z on the canvas takes it back.
- **Its menu** also shows it in its file, takes it off the card, and asks which place is meant when several fit.

- *Add what belongs to it* brings the rules and scripts of an element, or the elements of a rule.

**Names that files share:** in the text or the list, F12 on a class, an id or a `--variable` shows where it stands; a click goes there. F2 renames it in all files at once: places without a tick stay as they are.

**Classes as UML:** right-click a Python file or a folder, *Show classes as UML*. The diagram follows the code by itself.

- A hollow arrowhead leads to the class that is extended, an open one to a class that an attribute holds.
- Double-click the name of a class to edit its code alone.
- Double-click an attribute or a method to change its line. Enter saves it into the file. Another name goes to all places that you leave ticked.
- Right-click a class to add members, rename it, or make a new class.
- Relate two classes with the word `extends` to write that into the code. *Stop extending* on the arrow takes it out again.
- *Delete … from the project…* deletes code. It lists what still uses it and asks first.
- Removing a card changes only this view. *Show all classes again* on the group brings it back.

**Tests and documents beside their code:** right-click a Python file or a class, *Show its tests and documents*.

- The arrows "tests", "sets up" and "describes" follow the words in the files.
- Choose it again to add what is new. For a file, the message names what no test uses.

**Code as a nested list:** this works for HTML, XML, CSS, JavaScript, Python, C, C++, Java, Rust, bash, YAML and JSON. Right-click the file, *Open as nested list*.

**The structure of a program:** right-click a file or a folder with Python, C, C++, Java or Rust, *Show classes as UML*. A double-click on a class opens its code.

**The demo:** `./tasks.sh demo` opens a project in which every feature has its own canvas. `./tasks.sh demo --fresh` makes a new one and keeps the old one. The code of Django and bash is not a part of this project: *Run* the download card on their canvases to get it.

**Drawing:** D shows the tools; V R O D L A P T E take them, Shift makes them straight, Esc puts them away. Ctrl+C, X, V and D copy cards. *Line up …* is in the menu of several chosen cards.

**Looks of your own:** right-click a file or folder, *New look…*. A command gets the contents, `$FILE` and `$NAME`, and the card shows its answer: words, a picture, HTML or a table.

**A whole database:** *Scroll its contents* reaches every row and column; *PgDn* goes to the next table.

**Films and sounds:** the look *Preview* has a button, a bar for the place and one for the loudness. Space or a double-click plays and pauses.

**A web page in its card:** right-click an HTML file, *Represent as…*, *As a page*. Scripts and the internet are off there; *Open in browser* has them.

**Other programs:** right-click a file or folder, *Open with …*. The usual program of your system comes first.

**Colours:** the edge of a file card shows its type, and so does the word beside or below its name. Right-click any card, *Colour*, to give it a colour of its own.

**Scrolling inside a card:** right-click a card that shows words, *Scroll its contents*. Then the wheel goes down and up, Shift + wheel to the side, and Ctrl + wheel zooms. The bars can be dragged.

**A project's code:** works for Python, C, C++, PHP and JavaScript.

- Right-click the canvas, *Show how the code is connected*: arrows between the files and folders here. `G` arranges them. Ask again after the code changed.
- Right-click the canvas, *Analyse the relations…*: what stands out, in plain words. A click on a sentence leads to the files.

**New files:** right-click the canvas, *New text file…* or *New folder…*. Right-click a note, *Turn into a text file…*. Ctrl+Z puts the new file into the trash.

**The command `hypergraph`:** `./tasks.sh hypergraph find FOLDER` in the folder of this project; `./tasks.sh hypergraph --help` lists what else it can do. On cards it is there by itself.

**Your own applications:** what a program writes into a folder shows up here by itself. Things that have no card yet are counted at the bottom.

- Right-click the canvas, *Show what programs wrote here*: each thing becomes a note, arranged along its relations.
- These notes are only a view. Taking one off the canvas never takes anything away from the program.
- How to build one: [tutorials/build-your-own-application.md](tutorials/build-your-own-application.md).

**Everything in 3D:** press `3`, or the button *3D*. You see all relations of this canvas and of the folders below.

- Drag to turn, use the wheel to come nearer, and W A S D or the arrow keys to fly. Q and E go down and up. The middle button pushes everything sideways.
- Click a thing: all that is joined with it stays bright. Double-click it, or press Enter, to go to its canvas.
- Ctrl+F finds a thing and flies there. Home shows everything. F5 looks for changes.
- Esc leads back to the canvas.

**Very many relations:** from 2000 relations on, the canvas menu has *Keep the relations in a database*. Everything works as before, but changes and questions stay fast.

- The old text file stays in `.canvas` under another name.
- *Keep the relations as text* in the same menu leads back.
- In a terminal: `hypergraph store database` and `hypergraph store text`.

**What stands out:** right-click the canvas, *Analyse the relations…*. After a few seconds a list of sentences opens.

- Click a sentence to see its things. *What the analysis found…* in the same menu opens the list again.
- *Keep it as a note* writes the sentences on the canvas.
- It needs two more libraries: `pip install hypernetx xgi`. Everything else works without them.

**In the browser:** right-click a page → *Open in browser*. What you save shows there at once. Only this computer can see it, and only while the canvas is open.

## Scripts

![A script and its output](pictures/9-live-card.png)

Right-click a script → **Run**. Its card shows what it said last, when, and how it ended. A script is a file ending in `.py`, `.sh` or `.bash`, or one whose first line starts with `#!`.

- **Run every…** repeats it after that many seconds. *Stop* ends it, together with what it started. *Whole output…* shows more than fits on the card.
- **Nothing starts by itself.** A canvas remembers "every 5 seconds", but you have to press *Run* again after opening or reloading it. Leaving the canvas or closing the window stops its scripts.
- A script runs as you and can change your files. The lock on cards does not hold it back, so run only what you know.
- **Type a command:** right-click an empty place → *Add command…*, for example `df -h`. It runs in the folder of the canvas, when you choose *Run*. Double-click the card to change it; the new command waits for *Run* again.
- **Answer a program:** while it runs, double-click its card, or right-click → *Send a line…*. *End the input* tells it that nothing more comes. A program that repeats takes no input.
- It is no full terminal: `htop`, `vim` and password questions do not work.
- The output is never saved. *Represent as…* → *Preview* shows the source again.

## Monitors and meters

Right-click an empty place → **Add monitor…** → *Processor*, *Memory*, *Disks*, *Network* or *Biggest programs*. It starts at once. After you open the canvas again it waits for *Run*.

**Your own meter:** right-click a script or a command → *Represent as…*:

- **Big number** shows the last number it said.
- **Bars** show one bar for each name, with its latest number.
- **Line over time** shows the latest 300 numbers: one for each line, or one for each run with *Run every…*.

A note at the end of a pipe has the same looks.

**What your command has to say:** a line with a number, for example `Battery 81%`, `Memory 5.2/15.6 GB` or `Received 12 kB/s`. The words before the number are its name. A percentage fills a bar up to 100, a pair up to its second number. Other numbers are measured against the highest one.

- Without a number, and after an error, the card shows its words instead.
- *Rename…* gives a command a name. *Edit command…* still shows the command.
- *Biggest programs* compares: memory that programs share is counted for each of them.
- Leaving the canvas stops its monitors and forgets their past.

## Lines become cards and relations

1. Right-click a script or a command → **Turn its lines into cards**. An empty group appears, connected with a pipe.
2. Right-click the command → **Run**.

You can also draw a pipe to a group you have, or to a **portal**: then the cards land on the canvas behind it.

**What a line can say:**

| Line | Becomes |
|---|---|
| `Ann` | a card |
| `Ann`, `knows`, `Bob` with tabs between | a relation and both cards; in a shell: `printf 'Ann\tknows\tBob\n'` |
| `{"node": 1, "attrs": {"name": "Ann", "text": "more words"}}` | a card with a name and words |
| `{"edge": 1, "attrs": {"name": "knows"}}` | the name of a relation |
| `{"edge": 1, "node": 1, "direction": "tail"}` | the thing takes part in the relation; `tail` is the subject |

With `"gone": true` in it, a record says that something is gone. The line `{"all": true}` says that this was everything, for programs that never end. A whole HIF file works too: `jq -c . file.hif.json`.

- **Run again** and the cards follow: places, sizes and looks stay yours, names and words come from the program.
- **Gone:** what a complete run did not speak of is marked in orange. *Remove what is gone* in the menu of the group or of an empty place takes it away. After an error or *Stop*, nothing is marked.
- **Make it my own** lets you change a card; the program then leaves it alone. *Make all cards my own* does it for the whole group.
- A card that you remove comes back with the next run, as long as the program speaks of it. *Hide* it instead.
- Ctrl+Z skips what arrived. At most 5000 things and relations fit into one plug.
- A group or a portal at the **beginning** of a pipe sends what it holds as such lines, once for each run.

## The relations of another folder, live

Right-click a folder or a portal → **Show its relations here, live**. Two commands and a group appear and run. The group holds the relations of that folder and follows every change.

**What you change in the group is changed there too:**

- the word of a relation, its direction, or the whole relation when you remove it
- a new relation between two cards of the group (choose both, press **R**)
- Ctrl+Z sends the old state back

Good to know:

- Removing a *card* only takes it out of this view.
- `1 change waits` in the title of the group: it is not taken over yet. It is saved and goes out with the next *Run*. *Forget my changes* in the menu of the group gives it up.
- Files and notes get their names in their own folder, not here.
- After opening a canvas nothing runs. Right-click one of the commands → *Run 3 connected cards*.

**With your own programs:** a group between two pipes always works like this: `program | group | program`. The second program gets only what you change. Without the second pipe the cards are read-only.

**The command `hypergraph`** works in every script and command on a canvas:

| Type | You get |
|---|---|
| `hypergraph find --words` | the relations of this folder as sentences |
| `hypergraph find --about app.py --above` | what is said about one file, also in the folders above |
| `hypergraph pieces app.py` | of what a file consists: classes, functions, elements, paragraphs, with their lines |
| `hypergraph watch ../design` | the relations of a folder, and every change |
| `printf 'app.py\timplements\tplan.md\n' \| hypergraph change` | a new relation |

## Pipes

A pipe sends what one card says to the next, like `A | B` in a shell. It is a green arrow with the word `|`.

1. Click the script or command that sends, then Ctrl+click the one that reads.
2. Press **R** and choose `|`.
3. Right-click either card → **Run 2 connected cards**. Each card shows what it said.

- *Stop* on any card ends all of them. *Run every…* on one card repeats all of them.
- One card can send to several: each gets everything. Several can send to one: their lines are mixed as they come.
- Error messages stay on their own card and are not sent on.
- "Ended with its reader" means that the reader had enough, as with `yes | head`. It is no error.
- While it runs, you can type to the first card of a flow, not to those that are fed.
- A circle is refused, and the cards in it are named.
- The menu of the arrow can run and stop the flow too.

**See what passes:** below the word of the arrow stands how many lines went through and what the last one was, such as `19 lines · 97`. While the flow runs the arrow is thicker. Right-click it → *What passed…* lists the latest lines.

**On and on:** a program that never ends, such as `tail -f log.txt`, keeps its flow running. *Run every…* on any card or arrow repeats the whole flow, also one without a script. 0 ends it.

**Stop everything:** the line at the bottom says how many cards are running, also out of sight. Right-click an empty place → *Stop everything that runs*.

While a program runs, its card shows the newest lines. After a normal end it shows the beginning.

`awk` may hold its lines back while a slow flow runs. `awk -W interactive` helps where `awk` is `mawk`, as on Debian.

**A filter on the arrow:** type `| grep error` instead of `|`, or double-click the word of a pipe to change it. Only what the filter lets through arrives. When a filter fails, its arrow turns orange; right-click it → *What passed…* shows why.

**Notes and files at the ends:**

| | Sends | Receives |
|---|---|---|
| Note | its words | shows what arrives below its own words, the latest lines |
| File | its contents | no; use a command such as `tee file` |

- A note in the middle passes on what arrives, not its own words.
- What a note shows is never saved. It goes when you remove the pipe.
- A file that is a script is run instead of sent.

## Canvas links

A canvas link is a small card with an underlined name that leads to another canvas.

1. Right-click an empty place → **Add canvas link…**, then type a folder, click a suggested one, or *Browse*.
2. **Click** it to go there. **Right-click** → *Open in new window* to have both.

- Drag it to move it. To choose it without following it, use Ctrl+click or right-click.
- A portal can be turned into a link and back: right-click → *Show as a link* / *Show as a portal*.
- When the folder is gone, the link says so. It works again when the folder returns.

## Portals and links

![A portal and a link](pictures/2-portal-and-link.png)

1. Right-click a folder → **Open as portal**. You see that folder's canvas, live.
2. Right-click something inside the portal → **Use on this canvas**. You get a link (violet frame, ↗).
3. The link follows its original and is **read-only**, until you choose **Allow editing the original**.

![The menu of a link](pictures/3-link-menu.png)

- *Make a real copy* gives you a note of your own that no longer follows the original.
- When the original disappears, the link stays, shows the last known words, and works again when the original returns.
- Links can point at notes, files and folders. Only linked notes can be edited.

## Several windows

Right-click a folder or a portal → **Open in new window**. A portal opens the folder it looks into. Dock the windows with your window manager; each is named after its folder.

- Each window has its own perspective, undo and trail. Closing one leaves the others open.
- What you change in one shows in the portals, links and relations of the others within about a second.

**Canvas and graph side by side:** right-click an empty place → *Graph in a new window* (or list, or table). Both windows work on the same folder, and what you do in one shows in the other within about a second.

- Selection, zoom, undo and unlocked files belong to each window. Ctrl+Z takes back only what you did in *that* window.
- If both change the same thing at the same moment, the last one to save wins. If it was text, the other version is kept in `.canvas/` in files with `kept-<time>` in their names, and the line at the bottom says so.
- What was removed in one window and changed in the other at the same moment stays.

## Relations

![Relations](pictures/5-relations.png)

A relation says in words how cards belong together: `water.py` *implements* `plan.md`.

1. Click a card, then Ctrl+click one or more others. **The first card is the subject.**
2. Press **R** (or the *Relate* button) and type a word, or click a suggested one.

- Drag the word to bend the arrow. Double-click it to change it. Right-click it to go to an end, turn it around or remove it.
- **Relations** in the bar lists them all; type to search, click to go there. A card's right-click menu lists only its own.
- **A relation also shows in the folders below**, when everything it joins is there. It is paler and says "from …". It can only be changed where it was written; its menu takes you there.
- Removing a card removes its relations too. Undo brings both back.

- **A relation can point at a relation:** choose a card, Ctrl+click the word of a relation, press R.
- A long phrase is cut on the arrow. The list shows all of it.

### Your own kinds of arrows

Right-click an arrow → *Kind of arrow…*, or right-click the empty canvas → *Kinds of arrows…* → *New kind…*.

- **The word decides.** Every arrow with this word gets the look, also those that are there already. Capitals do not matter.
- **Where it holds:** in this folder and all below it, or everywhere when you tick the box. The nearest folder wins.
- **Roles**, with commas: `part, whole`. The first belongs to the card where the arrow starts, the last to all others. They stand beside the line when there is room.
- **Filter:** a command such as `| sort` makes the arrow a pipe. The command stands on the arrow behind the word, and runs only on *Run*. A `|` alone passes everything on.
- *Remove this kind* brings the usual look back. The relations stay, and Ctrl+Z takes it back.
- The word of a kind cannot be changed. Make a new kind instead.

### Between two canvases

1. Click a card and press **R**, or right-click it → *Relate with something on another canvas…*. The line at the bottom says what waits. **Esc** stops it.
2. Go to the other canvas: through a folder, a link or a portal, or in another window that is open.
3. Click the other card, press **R** and type the word. Inside an open portal, right-click the thing instead → *Relate “…” with this…*.

- Both canvases show their half as a tag: `→ implements · design/plan.md` where the relation starts, `← implements · src/app.py` where it ends. A click goes to the other thing.
- Right-click the tag to change the words, turn it around or remove it, from either side.
- The tag finds its own place near its card. When both things are on one canvas (one as a link), it is an ordinary arrow.
- It is kept once, in the nearest folder around both canvases, or in your home folder when there is none you can write in.
- The tag follows when you rename a file or rewrite a note while its canvas is open. It does not follow a file that moves to another folder.
- Pipes work only on one canvas. The graph, the list and the table do not show tags yet; the *Relations* list does.

## The graph

![The graph](pictures/6-graph.png)

Press **G**, or the *Graph* button. The same window now shows only what is related, and it reads from left to right: the subject, the word, the objects. C goes back.

- Drag things where you like them. Their places on the canvas stay as they are. Right-click an empty place → *Tidy up* lets the graph arrange itself again.
- Relating, editing, searching, hiding and undo work as on the canvas. Levels, sizes and groups belong to the canvas.
- Things in folded groups are shown too. Hidden things stay hidden.
- Right-click an empty place → **Most connected…** lists what takes part in most relations. A click goes there.

## List and table

![The table](pictures/8-table.png)

Press **L** for a list, **T** for a table, **C** for the canvas. These are the same cards, so everything you do here happens on the canvas too.

- **List:** groups with their cards below them, then everything else by name, relations last.
- **Table:** click the title of a column to sort by it, click again to turn it round.
- Shift+click chooses everything in between, Ctrl+click adds one row. The wheel scrolls.
- Double-click a group to see only what is in it.
- Moving, sizes, levels and folding belong to the canvas. A new note gets a free place below your cards there.

## Your own views

A view says what a window shows and how. Press **V**, or *Views* in the bar.

- *New view of what is shown…* begins with what you see now. *Save* keeps it, *Try* only shows it.
- **Names:** patterns with commas, such as `*.py, plan`. Without `*` or `?` a part of the name is enough. Notes and commands are searched in all their words.
- **Relations:** the same for the words on them. In the graph only things with such a relation are left.
- **Columns** and **letters** are for the list and the table.
- A click on a view in the list uses it, *Everything* leaves it. The line at the bottom says how many things are left out.
- Nothing on the canvas changes, and other windows do not notice.
- A new view can be used in every folder. Without the tick it belongs to this folder and the ones below.
- Right-click a folder → *Open with a view…* for a new window. In a terminal: `--view NAME`.

## Exchange with other programs

Right-click an empty place → *Export to HIF…* or *Import from HIF…*. [HIF](https://github.com/HIF-org/HIF-standard) is a common format of hypergraph programs.

- Export always makes a new file. It leaves out what is hidden and what was written in a folder above. Undo does not remove the file.
- Import makes a note for everything that is not here yet, below your cards. One Ctrl+Z takes it all back. Importing the same file again adds nothing.
- A relation needs two ends, so edges with one node are left out; the line at the bottom says how many.
- An arrow is shown even when the file says its edges have no direction. Export does not claim one then.

## When files change

You do not need to press *Reload*. Files that are added, removed, renamed or edited by any program show up within about a second. The line at the bottom says what came or went.

- New files appear below everything else. Press Home to see them all.
- A file that goes away keeps its place and relations for when it returns.
- Your undo, selection and unlocked cards stay as they are. Only a file that itself vanished or was renamed is locked again.
- Open portals and links follow their folders too.

## Real files

Every file and folder is **locked**. To change one:

1. Right-click its card → **Unlock for changes**. It gets an orange frame.
2. Right-click it again: *Rename on disk…*, *Move to folder…* or *Move to trash…*.
3. Changed your mind? **Ctrl+Z** takes it back, until you leave or reload this canvas.

- Only that one card is unlocked. It locks itself again when you leave or reload the canvas.
- Nothing is ever overwritten or erased. A taken name is refused, and *Move to trash* uses the trash of your desktop.
- A renamed file keeps its place, group and relations. A file that leaves the folder takes its card and relations along.
- *Copy file…* works without unlocking.
- Every change is listed in `.canvas/file_changes.log`.
- Links to the file on **other** canvases do not follow a new name or place; they say "Source not found".

## Unix links

A Unix link in the folder has a card like the file or folder it leads to. The line with `→` says where that is.

- **Double-click** a link to a folder to enter it, a link to a file to see the original on its own canvas. *Go to where it leads* in the menu does that for both.
- **Make one:** right-click a file or folder → *Make Unix link…*, then type a name or choose a folder. Or right-click an empty place → *Add Unix link…* and type what it should lead to. Ctrl+Z takes it back.
- **Cannot be reached** means that nothing is there, or that you may not look. The link stays and works again when the file returns.
- Renaming, moving or trashing a link needs *Unlock for changes* and never touches what it leads to.
- When you rename a file, Unix links to it are not corrected.
- A link written relative to its folder, such as `../notes`, cannot be moved to another folder, because it would lead elsewhere from there. Make a new one there.

## Groups

![A group](pictures/4-group.png)

Select two or more cards, press Ctrl+G. Drag the frame to move them together. Double-click its title to fold it into one card.

- **Take one out:** right-click the card → *Take out of “…”*. It moves beside the frame.
- **Put one in:** select the group and the card, right-click → *Put into “…”*.
- **Give it values:** right-click its frame → *Values…*, then one `name = value` per line. Notes inside show the value where they say `${name}`, and scripts inside get it as `$name`. In groups inside groups, the innermost one decides. The name of the group, and names and targets of portals inside, can use `${name}` too: a portal to `${project}/docs`.
- **See only the group:** right-click its frame → *Enter*, or *Open in new window*. New cards you make there join the group. Go back with the trail at the top.
- **Make it a real folder:** right-click its frame → *Turn into a folder…* and type a name.
  - The folder is made inside this one. Files move into it, and the arrangement, inner groups and relations go along.
  - Every real file in the group must be unlocked first, each one. If one is locked, nothing happens and it is named.
  - Notes become text files, unless you untick the box. Notes that use `${name}` stay notes.
  - Relations to things outside stay here, with links to what moved. Where that is not possible, nothing happens and the relation is named.
  - Ctrl+Z puts everything back and the folder in the trash, as long as nothing in the folder was changed.

## Saving

It saves by itself, about half a second after a change. The line at the bottom tells you when something could not be saved.
If a save file was damaged, it is kept in `.canvas/` with `kept-<time>` in its name. When only `hypergraph.json` is damaged, you still see your cards, without relations and groups.

Canvases from before 2026-12-28 kept everything in one file. The first save moves relations and groups to `hypergraph.json` and keeps the old file as `.canvas/shell_canvas.v4.json`.

Undo lasts until you leave the canvas or close the window.
