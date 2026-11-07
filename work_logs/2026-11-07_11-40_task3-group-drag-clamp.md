# Work Log — Task 3: group drag + clamp (2026-11-07)

Plan: `docs/superpowers/plans/2026-11-06-group-element-container-plan.md`,
Task 3 (group-box rendering and drag behaviour). Ledger:
`.superpowers/sdd/2026-11-06-group-element-container-plan/progress.md`.

## What was done

1. `actions.drag_group(canvas, group_box_id, dx, dy)` — moves the frame and
   every member by one delta (`c110d29`).
2. `_on_mouse_release` routes group-box drags to `drag_group`, so the dragged
   frame carries its members — the review issue-7 bug is fixed.
3. `_drag_group_member_with_clamp` clamps a member's release position into the
   group rect (same canvas, absolute coords); only a snapped-back release
   redraws. Members larger than the group center on it.
4. `open_container` rejects group-boxes — a group hosts no container view.
5. Review pass (dispatched reviewer, "with fixes"):
   - **Fixed (`8678a22`)**: an *open box* stamped as a member bypassed the
     clamp — membership now beats the open-box branch; the member predicate
     shares the group_mode truth (`is_group_box`); dead drawn store removed.
   - **Pinned**: stale cross-canvas `data.group_id` clamps nobody.
   - One finding needs the user: the executor's clamp-only ruling contradicts
     spec §7.1 drag-out text, and `take_out` cannot exit a group (it requires
     a real container) — so single-member group exit currently has no
     mechanism. Options presented to the user.

## Verification

- Red-green on all six Task-3-era tests (4 initial, 2 review fixes).
- `./tasks.sh test`: **107 passed** on the final tree; committed snapshots
  verified isolated (`c110d29` 105, `8678a22` 107).
- Ledger carries all rulings; deferred minors listed in the final message.

## Follow-up: drag-out settled (2026-11-07, later)

User chose "Explicit leave action": the clamp stays absolute; leaving a group
is `actions.leave_group(canvas, element_id)` (unstamps one member, drops it
from the group's members, keeps the group), with its context-menu item
committed into Task 4's scope. Spec carries it as ratified deviation 4.
Committed `25a2de9`; suite **108 passed**; ledger ruling updated to RATIFIED.
