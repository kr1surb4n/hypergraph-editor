# Work Log — Review Important fixes (2026-11-07)

Task: fix the eight Important issues from the second code review of the
group-element work (report archived in `~/.config/opencode/answers.md`).

## What was done

Split the previously uncommitted group-element work into per-task commits and
fixed each Important finding TDD-style (failing test first, watched it fail,
minimal fix, suite green):

1. **Commit split** — the mixed working tree became one commit per plan task:
   - `cfe8844` Task 1: canvas group-box/container helpers
   - `f4b0fda` Task 2: guarded group-box actions with directional bridges
   - `f6a744a` Task 3 slice: window group-branch fix (+ deduped test)
   - `a66dd37` docs: plan + spec, checkbox ticks, ratified deviations
2. **Duplicate test removed** — `test_group_box_renders_members` existed twice
   byte-identically in `test_window.py`; kept one.
3. **Dead group branch fixed** — group-box uris start with `free:`, so the
   plain box branch matched first and the group branch never ran; the group
   check now precedes it, and the label shows "(N members)" instead of leaking
   raw member uuids. Red-green: label assertions failed before, pass after.
4. **`ungroup_group` guarded** — it could delete any box element (folder boxes
   included); it now requires `canvas.is_group_box()` and raises `ValueError`
   otherwise. Red-green verified.
5. **`make_group_box` membership made consistent** — members from another
   canvas are rejected (`owner_of` identity check), and a member stolen from a
   previous group is removed from the old group's `members` list, keeping
   `members` in line with the `data.group_id` truth used by `group_members()`.
6. **`take_out`/`put` given one shared helper with direction** — bridges record
   `{"container": box_id, "direction": "out"|"in"}`; the container argument is
   validated (must resolve and have a child canvas). Idempotency kept.
7. **Test gaps closed** — tests for `put`, `ungroup_group` (happy + rejection),
   bridge bookkeeping, idempotency, unknown-container rejection, and the
   take-out test now asserts the bridge it is named after.

## Verification

- `./tasks.sh test`: **100 passed** on the final tree (was 93 before).
- Every commit snapshot re-verified green in isolated temp worktrees:
  `cfe8844` 90, `f4b0fda` 99, `f6a744a` 100, `a66dd37` 100.
- Red green: seven behavioural tests were observed failing before their fixes
  (`7 failed, 93 passed`) and passing after.

## Left open (deliberately)

- Task 3 remainder per the plan's new review notes: dragged group frame must
  carry its members; member clamping; `open_container` rejecting group-boxes.
- Minor review items (label helpers, `container_canvas` KeyError vs None).
- Plan deviations ratified in the plan doc: `take_out` signature,
  `close_container(canvas, box_id)`, directional bridge format.

## Follow-up: user decisions (2026-11-07, later same day)

The design draft was updated with the implemented state and shown. The user
ruled on the open items: **keep the group-box self-stamp**, make
`container_canvas` **quiet** (unknown ids return `None`), and **approved** the
design. Applied:

- TDD round: `test_container_canvas_returns_none_for_an_unknown_id` failed with
  KeyError first, then `container_canvas` gained owner/box-kind checks; suite
  green (101 passed); committed `11294c3` (snapshot verified isolated).
- Spec marked approved; §6 decisions recorded; build order remains §8.
- PROJECT_STATE decided table grew by three rows; NEXT_STEPS unblocked.
