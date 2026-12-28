# The road, step by step

Every single planned feature, with a mark for done or not: `FEATURES.md`.

Each step must work in the real window before the next one starts.

## Part one — the foundation

*You can arrange, inspect, link, look into and group everything in your folders. Files are never changed.*

| Step | What you can do after it | Design |
|---|---|---|
| 1. Core | (inside) ids, commands, rules, history | `design/foundation/step-01`, `step-02` |
| 2. Canvas | pan, zoom, select, move, resize, delete, **undo** | `step-05`, slice A |
| 3. Representations | show a card as name, preview, image, properties, note | `step-03`, slice B |
| 4. Safe saving | trust that nothing is lost | `step-06` |
| 5. Portals and moving around | enter a folder, come back, look inside in place | `step-04`, slice D |
| 6. Links | use a thing from another canvas; allow editing; make a real copy | `step-04`, slice C |
| 7. Groups | put cards together and fold them up | `step-04` 4.3a |

## Part two — meaning and power

| Step | What you can do after it | Decide first |
|---|---|---|
| 8. Named relations ✅ 2026-12-27 | say "this *implements* that", follow it, search it (two or more ends) | decided: yes, relations also show in the folders below |
| 9. File operations ✅ 2026-12-27 | really move, copy, link and delete files | decided 2026-12-25: every file is locked; you unlock the one card you want to work on |
| 10. Watching the disk ✅ 2026-12-27 | see new files without pressing reload | |

## Part three — the hypergraph

| Step | What you can do after it |
|---|---|
| 11. Graph view ✅ 2026-12-28 | press G and see the relations as a graph; relations about relations; HIF import and export; the most connected things |
| 12. Perspectives | the same canvas as list or table too (the graph came with step 11); one per window (rule 10 in `PROJECT.md`) |
| 13. Live cards | a script card that shows its latest output; groups that carry values (`${name}`) |
| 14. Materialize | turn a group into a real folder |
| 15. Several programs at once | merge edits without conflicts (start from the archive's `merge.py`) |
| 16. Dogfooding | organise this project inside itself |
| 17. Open in a new window (folders and portals ✅ 2026-12-28) | right-click a folder, a portal or a group → *Open in new window*; dock the windows with your window manager |

**About step 17** (asked for by the user on 2026-12-28)

- Wanted for sure: folders and groups. Portals: decided 2026-12-28, yes; it opens the folder the portal looks into.
- A **folder** is a canvas of its own, so this part needed nothing else and is built.
- A **group** lives on the same canvas as the window it came from. Two windows would then change one canvas, so step 15 comes first. Today the second one to save puts the other's version aside.
- A window on a group also needs a way to show only that group.

## How every step is done

1. Write what a person should be able to do, in one sentence.
2. Write a test that fails because they cannot.
3. Put the logic in a module that knows nothing about the window. Make the test pass.
4. Connect it to the window. Add a test that uses the real mouse and keyboard.
5. Look at a picture of the result.
6. Run `./tasks.sh test`. Commit. Update `PROJECT_STATE.md` and `NEXT_STEPS.md`.
