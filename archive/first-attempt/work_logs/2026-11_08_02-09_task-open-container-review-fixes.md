# Work Log — Task: Open Container review fixes (2026-11_08)

Follow-up to the dispatched code review of the group-element arc tail
(commits `1b7cc45..864904f`).

## What was asked

"using-superpowers review current state of work" → dispatched code reviewer →
act on its findings.

## Findings fixed (this round)

1. **Important — container view refresh path was broken.**
   - `_open_container`'s existing-view branch re-rendered via `_render_container`
     but the stored `_CONTAINER_VIEWS` entry lacked the `nodes`/`drawn`/`sizes`
     dicts the renderer expects (KeyError on refresh).
   - The renderer now deletes the hosted editor's children before re-adding
     (DPG container-stack failure otherwise).
   - The child window position is now re-applied on refresh, so an open
     container follows its hosting box when re-opened.
2. **Important — docs/state drift.**
   - Design/plan/PROJECT_STATE/NEXT_STEPS suite counts and commit attribution
     synced: final arc state is **122 passed**, final tree `864904f`.
   - Design §7.4 context-menu surface reconciled with the delivered group-oriented
     menu; design §7.1 (group-box `open_container` rejection) and §7.2/§11
     (container positioning) marked resolved/implemented.

## Verification

- `./tasks.sh test` → **122 passed** (fresh run before commits).
- New refresh-path assertions: open container → move box → re-open → child
  window follows box. RED (KeyError / dispatch failure) before the fix, GREEN after.

## Commits

- `cb4800c` fix(editor): follow and refresh open container views on open
- `9c90ea4` docs: sync group-element arc final state and context-menu surface

## Outstanding (not fixed, noted for later)

- Minor: hardcoded box name in GUI add-box actions; duplicated centre computation;
  design §6/§7/§11 open questions partially stale; work-log commit list omission;
  MANUAL_TESTS gaps (hand-made box scenario, container positioning scenario).
