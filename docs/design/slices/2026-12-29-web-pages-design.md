# HTML pages inside their cards (step 58)

**Goal:** a card of an HTML file shows the page as a browser shows it, not only its words.

- A new look, *As a page*, in *Represent as…*. It works for `.html`, `.htm` and `.xhtml`.
- An installed Chromium, Chrome or Firefox draws the page in the background, without a window and with an empty profile of its own. So no cookies and no history are in reach, and nothing of the user's browser changes.
- **Scripts do not run and the network is closed.** Opening a canvas may start nothing by itself, and a page must not tell anybody that it is looked at. Styles and pictures beside the file work. *Open in browser* shows the page with everything.
- The page is 900 dots wide and as high as it is, up to 12,000. It fits the width of the card; *Scroll its contents* goes down.
- The picture is cut into strips, and only those in sight are loaded.
- *Reload* draws again, for when only a style changed.
