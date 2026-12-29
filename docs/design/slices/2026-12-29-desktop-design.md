# Programs and icons of the system (step 57)

**Goal:** open a file or a folder with the program that the system uses for it, or with another one, and show the system's icon on its card.

- `desktop.py` reads what every desktop on Linux keeps in the same places (freedesktop.org): which type a file name means (`globs2`), which program is the usual one (`mimeapps.list`), which programs there are (`*.desktop`), and the icons of the chosen theme.
- Right-click a file or folder, *Open with …*: the usual program first, then the others. Programs for the terminal open in one.
- Nothing starts by itself, and the file itself is never run: only programs that say that they open such files are started, with the path of the file.
- A started program is on its own. It stays open when the editor closes.
- The icon stands in the upper right corner of the card. Without a theme or without a fitting icon the card looks as before. Icons are drawn small once and kept in a folder for the time of the program.
