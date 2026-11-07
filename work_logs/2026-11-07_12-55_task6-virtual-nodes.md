# Work Log — Task 6: virtual nodes (2026-11-07)

Plan: `docs/superpowers/plans/2026-11-06-group-element-container-plan.md`, Task 6.
Ledger: `.superpowers/sdd/2026-11-06-group-element-container-plan/progress.md`.
Base: debe1d1 (Task 5 complete).

## What was done

1. `_create_virtual_node(editor_tag, element_id, label)` — builds a DPG node
   (`virtual-<element_id>`) whose `user_data` points at a real element.
2. `_destroy_virtual_node(tag)` — deletes the virtual node.
3. `_take_out(canvas, element_id, container_box_id)` — creates the virtual node
   for the take-out bridge on the active editor, then records the bridge.
4. `_put(canvas, element_id, container_box_id)` — creates the virtual node inside
   the container view (`_CONTAINER_VIEWS`), then records the bridge.

## Verification

- RED: the three new tests failed (`module 'editor.window' has no attribute
  '_take_out'` / `'_put'` / `'_create_virtual_node'`).
- GREEN: `./tasks.sh test` → **119 passed** in 0.12s; task 6 marked complete.

## Notes

- Virtual nodes are visual bridges only; the real element never moves (its
  bridges list is what actions own).
