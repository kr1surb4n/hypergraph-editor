# Using it

```bash
./tasks.sh run ~/some/folder
```

Your files are never changed. Everything you arrange is kept in `.canvas/shell_canvas.json` inside the folder.

## Mouse

| Do this | To |
|---|---|
| Drag a card | move it (and everything else that is selected) |
| Drag the small corner of a selected card | resize it |
| Drag empty canvas, or the middle button anywhere | move the view |
| Wheel | zoom, or zoom the inside of an open portal |
| Ctrl+click | add a card to the selection, or take it out |
| Right-click | menu |
| Double-click | enter a folder or portal, edit a note, fold or unfold a group |

## Keys

| Key | Does |
|---|---|
| Ctrl+Z / Ctrl+Y (or Ctrl+Shift+Z) | undo / redo |
| Ctrl+G | group the selected cards |
| Delete | remove notes, portals, links and group frames (files are refused; hide them instead) |
| ] / [ | move the selected cards up / down one level |
| Shift+] / Shift+[ | put them on top of everything / below everything |
| Home / F5 / Esc | fit everything / read the folder again / close and deselect |

## Cards

![Cards](pictures/1-cards.png)

Right-click → *Represent as…* shows a file as its name, a preview, a picture or its properties.
*Hide* takes a card away; right-click the empty canvas → *Show hidden* brings it back.

**Text grows with its box.** Twice the box, twice the letters. The tighter side decides, so making a card only wider or only taller shows more text instead. A name stays readable when you zoom out, as long as its card has room for it.

**Levels.** Everything starts on level 0; between equals, the newer card lies on top. Move cards with the keys above, the *Up one* and *Down one* buttons, or the menu. The line at the bottom shows the level of the selected card. A group moves up and down with everything in it.

## Portals and links

![A portal and a link](pictures/2-portal-and-link.png)

1. Right-click a folder → **Open as portal**. You see that folder's canvas, live.
2. Right-click something inside the portal → **Use on this canvas**. You get a link (violet frame, ↗).
3. The link follows its original and is **read-only**, until you choose **Allow editing the original**.

![The menu of a link](pictures/3-link-menu.png)

- *Make a real copy* gives you a note of your own that no longer follows the original.
- When the original disappears, the link stays, shows the last known words, and works again when the original returns.
- Links can point at notes, files and folders. Only linked notes can be edited.

## Groups

![A group](pictures/4-group.png)

Select two or more cards, press Ctrl+G. Drag the frame to move them together. Double-click its title to fold it into one card.

## Saving

It saves by itself, about half a second after a change. The line at the bottom tells you when something could not be saved.
If the save file was damaged, or another program wrote it, the other version is kept as `.canvas/shell_canvas.kept-<time>.json`.

Undo lasts until you leave the canvas or close the window.
