# Where it stands — 2026-12-27

**Part one (the foundation, slices A–D) is finished.** You can arrange, inspect, link, look into and group everything in a folder.

**Part two (steps 8–10) is finished too:** named relations, changing real files on purpose, and following the disk by itself.

| Works | Proven by |
|---|---|
| Move, resize, delete, hide, undo, redo | `test_scene_commands.py`, `test_canvas_window.py` |
| Six ways to show a card; text stays inside | `test_drawing.py` |
| Safe saving: damaged, foreign and unwritable save files; renamed and vanished files | `test_safe_saving.py`, `test_session.py` |
| Portals: enter, come back, look inside, nested, loops stopped | `test_session.py`, `test_portal_window.py` |
| Pipes between scripts, commands, notes and files, with filters | `test_pipes.py`, `test_filters.py`, `test_pipes_window.py` |
| Seeing what passes, repeating flows, stopping everything | `test_passing.py`, `test_pipes_window.py` |
| Seeing what is in a file | `test_seeing_files.py`, `test_documents.py`, `test_files_window.py` |
| Editing text files | `test_editing_text.py`, `test_editing_window.py` |
| Coloured code, line numbers, indenting | `test_code_editing.py`, `test_editing_window.py` |
| Rich notes, written on the card | `test_rich_notes.py`, `test_writing_notes_window.py` |
| The demo project, `./tasks.sh demo` | `test_demo.py` |
| The README and the pictures from the making | `test_readme.py` |
| Drawing, lining up, copy and paste | `test_sketches.py`, `test_drawing_window.py` |
| Looks of the user, made by commands | `test_own_looks.py`, `test_own_looks_window.py` |
| All rows and columns of a database | `test_big_tables.py` |
| Films and sounds play in their cards | `test_playing.py`, `test_playing_window.py` |
| HTML shown as a page in its card | `test_web_pages.py` |
| Programs and icons of the system | `test_desktop.py`, `test_programs_window.py` |
| C, C++, Java, Rust as UML | `test_program_classes.py`, `test_classes_window.py` |
| C, C++, Java, Rust, bash, XML as lists | `test_more_languages.py` |
| Types of files, colours of cards | `test_types_and_colours.py` |
| Scrolling inside cards | `test_scrolling.py`, `test_scrolling_window.py` |
| Connections of code: Python, C, C++, PHP, JavaScript | `test_code_links.py`, `test_code_arrows.py`, `test_code_arrows_window.py` |
| New text files and folders, a note becomes a file | `test_new_files.py`, `test_new_files_window.py` |
| Own applications: easy library, every language, examples, seen in the editor | `test_easy.py`, `test_talking.py`, `test_examples.py`, `test_own_applications.py`, `test_own_application_window.py` |
| Flying through everything in 3D | `test_space.py`, `test_flight.py`, `test_flight_window.py` |
| Big libraries in a database | `test_database.py`, `test_library_in_database.py`, `test_database_window.py` |
| What stands out among the relations, in plain words | `test_whole.py`, `test_analysis.py`, `test_analysing.py`, `test_analysis_window.py` |
| Tests, fixtures and documents joined to their code | `test_joined.py`, `test_joined_cards.py`, `test_classes_window.py` |
| Changing the code by changing the UML | `test_python_names.py`, `test_python_changes.py`, `test_changing_classes.py`, `test_classes_window.py` |
| Python classes as UML that follows the code | `test_python_classes.py`, `test_class_cards.py`, `test_classes_window.py` |
| Names that files share: following, renaming | `test_shared_names.py`, `test_following_names.py`, `test_names_window.py` |
| Pieces of any files on a card, the web browser | `test_gathered.py`, `test_piece_cards.py`, `test_serving.py`, `test_pieces_window.py` |
| Code as blocks | `test_blocks.py`, `test_code_words.py`, `test_nested_list_window.py` |
| Changing rows, suggestions for HTML | `test_arranging.py`, `test_html_words.py`, `test_changing_rows.py`, `test_nested_list_window.py` |
| Files as nested lists, copying chosen rows | `test_nested_lists.py`, `test_choosing.py`, `test_nested_list_window.py` |
| Pieces of files, patches (inside) | `test_pieces.py`, `test_patches.py` |
| The library as commands, changes that go back | `test_library_commands.py`, `test_sending_back.py`, `test_library_window.py` |
| Your own views | `test_saved_views.py`, `test_views_window.py` |
| Your own kinds of arrows | `test_kinds.py`, `test_kinds_window.py` |
| Relations between things on two canvases | `test_across.py`, `test_across_window.py` |
| Relations and groups in the library; two files, one canvas | `test_library.py`, `test_library_and_canvas.py` |
| Lines become cards | `test_arrivals.py`, `test_arrivals_window.py` |
| Meters and monitors | `test_meters.py`, `test_meters_window.py` |
| Unix links | `test_unix_links.py`, `test_unix_links_window.py` |
| Links to other canvases | `test_canvas_links.py`, `test_canvas_links_window.py` |
| Links, read-only until allowed, real copies | `test_links.py`, `test_links_window.py` |
| Titles follow the height, letters sized with keys; names stay readable when zoomed out | `test_drawing.py`, `test_letters.py`, `test_letters_window.py` |
| Levels: which card lies on top | `test_levels.py`, `test_canvas_window.py` |
| Relations: write, follow, search; shown in the folders below | `test_relations.py`, `test_relation_drawing.py`, `test_relations_window.py` |
| The graph: arranging, moving there, most connected | `test_graph.py`, `test_graph_window.py` |
| Scripts with their output; values of groups | `test_live_cards.py`, `test_live_cards_window.py` |
| The list and the table | `test_rows.py`, `test_rows_window.py` |
| Exchange with other programs (HIF) | `test_hif.py`, `test_graph_window.py` |
| A folder or portal in a window of its own | `test_new_window.py`, `test_second_window.py` |
| Several windows on one canvas: merging, undo per window, saving at the same moment | `test_sharing.py`, `test_second_window.py` |
| A group shown alone, here or in its own window | `test_group_window.py`, `test_second_window.py` |
| Groups; taking cards out and putting them in | `test_scene_layout.py`, `test_group_members.py`, `test_canvas_window.py` |
| Choosing with a rectangle; finding a card; opening a folder | `test_canvas_input.py`, `test_finding.py`, `test_find_and_open_window.py`, `test_browse_window.py` |
| Real files: locked, unlocked per card, never overwritten, undo | `test_real_files.py`, `test_real_files_window.py` |
| A group becomes a real folder: all or nothing, undo | `test_make_folder.py`, `test_make_folder_window.py` |
| Typed commands, input, values in names and portal targets | `test_commands.py`, `test_commands_window.py` |
| Changes on disk show by themselves; undo survives them | `test_watching.py`, `test_watching_window.py` |
| Everything else leaves user files untouched | `test_house_rules.py` |

What is still missing: `docs/FEATURES.md`.

## Known limits

- A file that is renamed and edited within the same half second counts as gone and new.
- Between cards that touch, there is no room for the arrow; only the word shows. Move the cards apart.
- Relations are read from the folders above up to the home folder.
- When a group becomes a folder with its notes as files, a note that was the screen of a pipe is a file then, and the pipe is refused.
- Unix links are not corrected when the file they lead to is renamed; they say "Cannot be reached".
- The trash works only for files on the same disk as the home folder; others are refused.
- When one window removes a note it just made with Ctrl+Z, changes another window made to that note go with it.
- When a group becomes a folder, links on other canvases to what was in it say "Source not found".
- Ctrl+Z on a new folder is refused as soon as anything in it was changed, also when only a card was moved there.
- Programs that need a real terminal (`htop`, `vim`, password questions) do not work on a card.
- A command that is taken off the canvas is stopped at once, without asking.
- When the window is killed or crashes, a script it was running goes on.
- In a very tangled graph arrows run behind cards that they do not belong to.
- Two HIF files with the same file name and the same numbers count as one file.
- More than 5,000 things in one HIF file are refused.
- A very big file makes the window wait while it is copied.
- A link does not follow an original that was renamed; it is marked "Source not found".
- A group's title can be hidden behind cards that sit right above the group; raise the group (`]`) to see it.
- Undo is per canvas and ends when you leave it.
- Tests: once, on 2026-12-25, a window test could not open its hidden screen ("Failed to open display"). It did not happen again in 280 repeated starts, so the cause is not known. Screens now start one at a time and never reset themselves.

The first attempt is in `archive/first-attempt/`; nothing depends on it.
