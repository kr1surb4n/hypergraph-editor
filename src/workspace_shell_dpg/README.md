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
| `persistence.py`, `folder_scene.py` | the save file, and matching it with the folder |
| `sources.py` | links: find, read and write the original |
| `views.py`, `markdown.py`, `page.py` | what a file is, read into a page of words, tables or bytes, and laid out for a card |
| `properties.py`, `image_preview.py` | facts about files; pictures, SVG and samples of fonts |
