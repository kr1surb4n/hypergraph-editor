# AGENTS.md — Global Agent Instructions

## Skills Invocation (REQUIRED FIRST)

**Every task starts with `using-superpowers`, then invokes the appropriate skill:**

| Task Type | Skills to Invoke |
|-----------|------------------|
| Building new feature | `using-superpowers` → `brainstorming` → write design doc → `writing-plans` → `executing-plans` |
| Fixing a bug | `using-superpowers` → `systematic-debugging` → (`test-driven-development` if needed) → `verification-before-completion` |
| Parallel tasks | `using-superpowers` → `dispatching-parallel-agents` |
| Review cycle | `requesting-code-review` (task complete) / `receiving-code-review` (implementing feedback) |
| Session went wrong | `using-superpowers` → `diagnosing-superpowers` → (`report` if bug) |
| Ready to commit | `verification-before-completion` |

See `docs/history/2026-11-04-skill-workflows-design.md` for detailed skill workflows.

---

## Project-Specific Workflow

### Way of Working (agreed 2026-10-30)

**Top-down, small steps, small models.**

1. Start at highest abstraction; write smallest model + test
2. One requirement per iteration
3. Editor is first consumer; extract interface from actual calls
4. Model is contract: project → pane → element → relation → group
5. Nothing from chat snippets goes in unrun
6. Each iteration: tests green, log appended, state files updated, one commit

### Progress States

- **Model** — dataclasses + tests, no UI. Must pass before next layer.
- **Canvas** — infinite canvas with nodes, notes, arrows, boxes, autosave.
- **Store** — `.canvas/` sidecars, then conflict-free merges across processes.
- **Graph** — relations are elements, N-ary from start; HIF in and out.
- **Perspectives** — per-element forms, pane forms, box environments.
- **Materialization** — a virtual place becomes a real folder.

---

## Logging

Refer to `~/.config/opencode/agents/global-rules.md` for full policy.

- Work logs: `docs/history/work_logs/YYYY-MM-DD_HH-MM_task-slug.md`
- The summary given to the user after a finished task goes word for word into that task's work log, under `## Summary`, before the last commit (asked by the user, 2026-12-28)
- State sync: `PROJECT_STATE.md`, `NEXT_STEPS.md`
- No task complete until log + state files updated + committed

---

## Layout

- `src/hypergraph_library/` — relations and groups in readable files; four doors: get, find, change, watch. Never imports the editor.
- `src/workspace_core/` — ids, commands, rules, history, representation registry. No UI.
- `src/workspace_shell_dpg/` — the canvas. Only `*_dpg.py` files may import DearPyGUI.
- `tests/unit/` — fast, no window. `tests/gui/` — the real window on a private virtual screen.
- `docs/` — `PROJECT.md` (what and why), `ROADMAP.md`, `PLAN_PART_ONE.md`, `design/`, `history/`.
- `archive/first-attempt/` — the old editor. Do not import it, do not extend it.

---

## Testing

- **Unit**: strongly isolated (`tmp_path`, no shared state)
- **GUI**: `tests/gui/harness.py` moves a real mouse; needs `Xvfb` and `xdotool`
- **No tautologies**: tests must be able to fail
- **Gate**: `./tasks.sh test` before any commit

---

## Settings

- **Python**: 3.13
- **Test Command**: `./tasks.sh test`
