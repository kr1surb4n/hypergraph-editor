# Letter sizes (step 20) — design

**In one sentence:** resizing a card never changes the letters of its contents; you change those yourself, on whatever is selected.

**Decided by the user (2026-12-28):** the title follows the card's height and is cut with `…`, which goes away when the card gets wider. Contents do not resize by themselves; they have a menu entry and two universal key sequences, "font −" and "font +", on the selected object.

## What a person does

- Select one or more things, press **Ctrl +**, **Ctrl −**, or **Ctrl 0** for the normal size. The menu has the same under *Letters*.
- Make a card taller for a bigger title, wider for more of the title.

## What the keys size

| Selected | Sized |
|---|---|
| Note, command, or a card that shows text | the contents |
| Card that shows only its name, or a picture; group | the name |
| Open portal | everything inside it, by zooming |
| Closed portal, arrow, list, table | refused, with the reason |

One rule: the keys size what is there to read.

## Rules

- One step is a quarter bigger. From half to ten times the normal size.
- Several selected things each go one step from where they are. One Ctrl+Z takes it back.
- The size belongs to the card on this canvas (`letters` in the save file, left out when normal). A link has its own.
- A title above contents grows more slowly than the card (four times as high, twice the letters), so that a tall card shows more contents. On a card that is only a name it grows with the card.
- A name never gets higher than its card.
- The name of an open group still follows the size of its frame, because nobody resizes that frame by hand.

## Approaches

| | Way | Result |
|---|---|---|
| chosen | keys and menu on the selection | the same everywhere, works with several things at once |
| – | Ctrl+wheel over a card | hard to find, and Ctrl+wheel is zoom elsewhere |
| – | letters grow with the box, as before | the user found it bad: a bigger card did not show more |

**Changes for old canvases:** cards that were made big to get big letters now show normal letters and more text.
