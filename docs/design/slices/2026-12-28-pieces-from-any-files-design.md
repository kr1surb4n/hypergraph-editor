# Pieces from any files on one card (step 42)

**Goal:** a card shows chosen pieces of any files of the project. A change in one place shows in all others, and in the web browser.

**A card of pieces** has the kind `pieces`. In the canvas file it keeps, for each piece, the path of its file and a mark (step 38): what the piece is, not its words. The words are read from the file each time it changes, so there is one truth, the file.

- **Making one:** choose rows in a nested list → right-click → *Show on the canvas*, or *Add to “…”* for a card that is there already. So one card can hold an element of a page, its rule and its script.
- **Editing:** double-click a piece on the card. The editor holds only this piece, without its indentation. Ctrl+S puts it back into its file, like any saved text; Ctrl+Z on the canvas takes it back.
- **Others:** cards look at their files as often as at the folder. A piece found again only by its likeness is remembered anew.
- **Several places fit:** the card says so; its menu offers the places. **Gone:** the card says so and keeps the mark, because the piece may come back.

**In the browser:** right-click a page → *Open in browser*. The user's own browser opens it from a small server.

- Only this computer can reach it (127.0.0.1), on a port the system picks. It answers only questions for that very address, and none that another web page asks.
- It gives only files inside the folder, reads only, and nothing whose name or folder begins with a dot, and no link that leads out of the folder.
- The page gets one line of script, only in what is sent, not in the file. When a file that the page used changes, the page loads again; a changed style is only swapped, so the page keeps its state.
- It ends with the window, or when the canvas is left. Nothing starts by itself.

**Not in this step:** typing in a card directly, pieces of files without known pieces, unsaved words in the browser.
