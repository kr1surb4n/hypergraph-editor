# Pieces of files, and patches (step 38) — design

**In one sentence:** the library can say of what parts a file consists, find a part again after others edited the file, and change exactly that part.

**From the approved plan:** "A piece is the smallest editable part of a file. It knows its exact place." "A patch is the smallest change of text that does what you asked. One edit can hold patches for several files and is undone as one." "Matched by place, kind, name and content. When two fit equally well, the program asks."

This step works inside. Step 39 shows pieces, 40 and 41 edit them. Only one thing can be tried now: `hypergraph pieces FILE` lists the pieces of a file.

## Pieces

| Files | Pieces |
|---|---|
| HTML | elements, attributes, texts, comments; CSS and JavaScript inside |
| CSS | rules, declarations, at-rules, comments |
| JavaScript, Python | imports, classes, functions, variables, statements, branches (`else`, `except`, `case`), comments |
| JSON, YAML | pairs, items |
| Markdown, plain text | sections, paragraphs, blocks of code |

- A piece has a kind, a name (`ul#menu.big`, `color`, `Shop`), its place, its parent and the pieces in it. The places of its name and its value are known too.
- A broken file still has pieces. The library says at which lines it does not understand it.
- Pieces are read from the file each time and saved nowhere. The file is the truth.

## Finding a piece again

A **mark** is what one has to remember of a piece: kind, name, the names around it, which one of several it is, its first words, and what stands right beside it.

- Same words, or same name at the same place in the file's structure: found.
- Other name or moved: found when its words are still similar.
- Several fit equally well: all of them are given, so that the program can ask.
- Nothing fits: gone. A method with the same name in another class is not taken for it.

## Patches

- One edit holds patches for any number of files. **All are written or none:** every file is checked first, and when a later one cannot be written, the earlier ones get their old content back.
- A file that somebody changed since it was read is not written.
- What a patch does not touch stays byte for byte, with its encoding and line breaks. New lines get the line breaks of the file.
- Taking back works the same way, and refuses when the file has other words by now.
- The library can tell beforehand that an edit would break a file that was sound.

## Approaches

| Way | For | Against |
|---|---|---|
| **tree-sitter for all languages (chosen, in the approved plan)** | exact places, broken files, one way for all | seven small packages, 4 MB |
| Python's own parsers (`html.parser`, `ast`, `json`) | nothing to install | no exact places in JSON, nothing for CSS and JavaScript, `ast` gives up on broken files |
| Write out the whole file from a tree | simple editing | loses spacing and comments |

The rest of the library still runs without tree-sitter; only this part needs it.

## Not in this step

Keeping marks in the library (comes with the first relation to a piece, step 42), adding and moving pieces with commas and indentation (40, 41), editing through the window.
