# Work Log — 2026-11-11 — Task 6: Tutorial for extending the editor/shell with a new representation

## Task
Write the Plan 3 tutorial that shows how to extend the drawlist shell with a new
representation: define a `RepresentationSpec`, register it, map actions/menu items to
`workspace_core` commands dispatched via `Dispatcher`, reflect the view hints in the
drawlist, and persist durable state in `.canvas` (and how ephemeral helpers differ).
Use the shipped Fallback and Virtual note implementations as the worked example.

## Change this round
- Created `docs/tutorials/extending-representations.md` (602 lines, documentation only).
  Structure:
  - §0 file map (contract → registry → menu → scene/state → adapter → persistence → tests).
  - §1 what already ships: `FALLBACK_SPEC`, `VIRTUAL_NOTE_SPEC`, `default_registry()`,
    and the `resolve_default()` precedence chain.
  - §2 define a `RepresentationSpec` (field-by-field notes: `applicable`, `priority`,
    `view_kind`, `content_hint`, `id`).
  - §3 register it (`register`, `get`, `specs`, `set_context_default`).
  - §4 actions become commands (`ActionDescriptor`, `command_factory`, `enabled`, command
    scopes, undo rules, the generated "Represent as..." entries, target-free vs
    target-aware factories).
  - §5 menu items (`build_context_menu` sections, which entry is checked and why).
  - §6 apply the command (`SceneState._apply_command`, dispatcher round trip, policy and
    history seams).
  - §7 reflect the view hints in the drawlist (`SceneCard.representation_id`, a minimal
    `render()` branch, the no-node-editor / no-legacy-coupling rule).
  - §8 persist durable state in `.canvas` (document shape, atomic write, durable vs
    ephemeral table, the three places a new durable field must be wired).
  - §9 worked example: a "Task" representation for notes, eight steps end to end.
  - §10 how to run the tests and the manual DPG smoke.
  - §11 rules to keep; §12 follow-on representation targets.

## Accuracy work
- Read the implemented APIs (`workspace_core/representations.py`, `workspace_shell_dpg/
  scene.py`, `menu.py`, `representation_defaults.py`, `persistence.py`, `adapter_dpg.py`,
  `commands.py`, `dispatcher.py`, `policies.py`, `history.py`) before writing.
- Ran a scratch script (`/tmp/opencode/verify_tutorial.py`) against the real code to
  prove every behavioural claim in the tutorial: `represent_as_action()` payload,
  `set_representation_command()` payload, menu model shape and checked entry,
  `KeyError` for an unknown id, `ValueError` for an explicit id that does not apply,
  the target-aware action flow, ephemeral notes staying on `fallback`, and the
  `SceneCard` field list. All claims verified.
- Two claims were wrong in the first draft and were corrected against the code:
  - the menu example marked "Virtual note" as checked; the card's own
    `representation_id` wins over the registry default, so a fresh note card shows
    "Card" as checked;
  - the `render()` snippet used `registry.get(card.representation_id)`, which raises
    `KeyError` for a card carrying an id the registry does not know; it now uses a safe
    lookup, the same way `menu.current_representation_id()` does.

## Verification
- Brief step 2 command:
  `rg -n "fallback|virtual_note|set_representation|Represent as" docs/tutorials/extending-representations.md hypergraph-easy-library/src/workspace_core/representations.py hypergraph-easy-library/src/workspace_shell_dpg`
  → 55 matching lines; every name used in the tutorial matches the implementation
  (`fallback`, `virtual_note`, `set_representation`, `Represent as...`).
- File-pointer check: every repository path named in the tutorial exists (the only
  non-existent paths are `.canvas/shell_canvas.json`, the data file the tutorial
  describes, and `representation_tasks.py`, the module the reader is told to create).
- `./tasks.sh test` → **215 passed**.

## Files Touched
- `docs/tutorials/extending-representations.md` — new tutorial (this task).
- `work_logs/2026-11-11_01-09_task-6-tutorial-representations.md` — this log.
- `PROJECT_STATE.md`, `NEXT_STEPS.md` — state sync for this task.

## Notes
- `docs/superpowers/specs/2026-11-10-plan-3-representation-foundation-design.md` was
  already modified in the working tree before this task started (approved-spec edits).
  It was left untouched and uncommitted by this task.

## Fix round 1/5 (2026-11-11, commit `c6e724f`)
- Review finding: tutorial §7 misstated the `render()` seam — it showed a `registry`
  parameter and said "pass it into `render()` from there", but never showed the real call
  site (the `redraw()` closure in `main()`), so following it left `registry=None` and the
  per-representation branch never fired.
- Fix: §7 rewritten with a "What the shell does today" part (quotes the implemented
  `render(scene, camera, drawlist)` signature and the `redraw()` call site) and a
  three-step extension part (widen the signature → pass the registry from `redraw()` →
  branch on `view_kind`), plus an explicit "skip step 2 and nothing happens" warning.
  §9 Step 6 updated to point at the §7 wiring.
- Verified: §7 claim script against `adapter_dpg.py` (all PASS, and `render()` confirmed
  to have exactly one call site); `registry` assigned at line 111 before `redraw()` is
  defined at line 128 (so the closure capture holds); brief Step 2 `rg` check still 55
  matches; `./tasks.sh test` → 215 passed.

## Next
- Task 7: verification, exports, and handoff for Plan 3.
