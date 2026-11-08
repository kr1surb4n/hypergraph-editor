# Work Log — 2026-11-08 — Sub-plan B follow-up: reconcile close + pan follow-up

## Task
Sub-plan B follow-up on the user's reported issues:
1. Box not showing after closing child-window — second close path found: `_reconcile_container_views`
   (the X-button / reconcile close) also closes boxes without redrawing, so the box was not restored.
2. Child window moving with panning — Task 5 scroll-follow already implemented and regression-tested.

## TDD
- RED: test_closing_a_container_by_reconcile_restores_the_box (box not restored -> True) -> GREEN after
  adding `_redraw()` to `_reconcile_container_views` when it closes a box.
- Full suite: 144 passed.

## Verification
- ./tasks.sh test -> 144 passed.

## Next
- Sub-plan C: entity owns canvas coordinates (canonical state move).
