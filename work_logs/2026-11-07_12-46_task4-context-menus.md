# Work Log — Task 4: context menus (2026-11-07)

Plan: `docs/superpowers/plans/2026-11-06-group-element-container-plan.md`, Task 4.
Ledger: `.superpowers/sdd/2026-11-06-group-element-container-plan/progress.md`.
Predecessor: Task 3 complete, drag-out settled (clamp-only + `leave_group`).

## What was done

1. `_on_right_click` now hit-tests drawn nodes against the cursor; a hit shows
   the element menu, a miss shows the canvas menu (`_build_context_menus`).
2. `_element_menu_items(state, element)` maps the element shape to
   `(label, callback)` entries:
   - open group-box → `Close Group` / `Ungroup`
   - closed group-box → `Open Group` / `Ungroup`
   - group member → `Leave Group`
   - folder box → `Open in Tab`
   - hand-made box → none (the canvas menu answers)
3. `_show_element_menu(element_id, mouse_pos)` remembers the hit
   (`menu_element_id`), rebuilds the popup menu and shows it at the cursor.
4. Action wrappers: `_close_group`, `_open_group`, `_leave_group`,
   `_ungroup_group` refresh + save after each.
5. Hide/show with the context menu: new groups start open
   (`actions.make_group_box`), and `Canvas.visible` hides the stamped members of
   a closed group-box while keeping the group itself visible.

## Verification

- RED first: menu mapping / Open in Tab / Leave Group / hide tests all failed
  before the window implementation (`_element_menu_items`,
  `_show_element_menu` did not exist).
- GREEN: full suite `./tasks.sh test` → **114 passed** in 0.10s.
- Task marked complete via the executing-plans task-done script (base 09ae821).

## Notes

- The group-box open-label format changed with the open-group default: open
  groups render as container-style labels (`▼ box: team (2 members) (200×120)`),
  closed groups as `group: team (2 members)`.
