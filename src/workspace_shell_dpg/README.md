# workspace_shell_dpg

The canvas. Only `*_dpg.py` files know the window toolkit; a test checks it.

```
mouse, keys ── adapter_dpg ── interaction ── command ── session ── SceneState ── scene
                    │                                      │
               dialogs_dpg                            persistence, sources
                    │                                      │
               painter_dpg ◄──── drawing (a list of shapes) ◄──┘
```

| File | Job |
|---|---|
| `session.py` | one open canvas: run, undo, save, enter, look inside, link |
| `scene.py`, `scene_state.py` | the cards, and the only code that changes them |
| `interaction.py`, `gestures.py`, `hittest.py` | what a click, drag or wheel means |
| `drawing.py`, `text_layout.py` | what to draw, as plain data |
| `menu.py` | menus and command builders |
| `persistence.py`, `folder_scene.py` | the save files, and matching them with the folder |
| `sending.py` | what the user changed on cards of a program, and the lines that say it |
| `saved_views.py`, `view_dialog_dpg.py` | your own views: what fits them, where they are kept (`.canvas/views.json`), and the dialog |
| `fields_dpg.py` | the parts that both dialogs are made of |
| `kinds.py`, `kind_dialog_dpg.py` | kinds of arrows: which hold here, how they are changed, and the dialog for it |
| `across.py` | relations between things on two canvases, and what waits for its other end |
| `two_files.py`, `names.py` | what goes to the library (`src/hypergraph_library`) and what stays here; what things are called there |
| `sources.py` | links: find, read and write the original |
| `views.py`, `markdown.py`, `page.py` | what a file is, read into a page of words, tables or bytes, and laid out for a card |
| `documents.py`, `databases.py`, `media.py` | office documents, SQLite, and PDF, video and sound with the help of other programs |
| `piece_cards.py` (with `hypergraph_library/gathered.py`) | cards that show pieces of any files, and editing one of them |
| `analysing.py` | asks another process what stands out among the relations, or where everything lies in space |
| `flight.py` | the 3D picture: the eye, what it sees, what a click meets |
| `flight_dpg.py` | its buttons, mouse and keys in the window |
| `joined_cards.py` | cards with the tests and documents of some code, and their arrows |
| `class_cards.py` | class diagrams: the cards, how they follow the code, and the arrows between them |
| `rename_dialog_dpg.py` | asks for a new name for something that files share, and in which places |
| `serving.py` | shows a folder to the web browser of this computer |
| `piece_list.py` (with `hypergraph_library/choosing.py`) | a file as rows that fold, and which are chosen; the text editor shows it in place of the words |
| `row_line.py` (with `hypergraph_library/arranging.py` and `html_words.py`) | the line in which one row is typed, and its suggestions |
| `text_files.py` (with `hypergraph_library/texts.py`), `text_buffer.py`, `text_view.py`, `text_editor.py` | editing text: reading and saving, the words and undo, rows and drawing, keys and mouse |
| `note_lines.py`, `note_view.py`, `note_editor.py` | rich notes: reading Markdown line by line, rows on the card, writing and formatting |
| `code_colours.py`, `colouring.py` | finding the colours of code; the helper program that does it while one types |
| `indenting.py` | steps at the beginning of lines |
| `typing_dpg.py` | catches typed letters for the text editor |
| `shelf.py` | keeps the pages that were read; slow files are read in the background |
| `properties.py`, `image_preview.py` | facts about files; pictures, SVG and samples of fonts |
