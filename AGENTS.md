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

See `docs/superpowers/specs/` for detailed skill workflows.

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

- Work logs: `work_logs/YYYY-MM-DD_HH-MM_task-slug.md`
- State sync: `PROJECT_STATE.md`, `NEXT_STEPS.md`
- No task complete until log + state files updated + committed

---

## Testing

- **Unit**: Strongly isolated (`tmp_path`, no shared state)
- **Acceptance**: Ordered, run whole (`./tasks.sh test-acceptance`)
- **Test naming**: `R#` from `docs/superpowers/specs/2026-11-02-test-requirements.md`
- **No tautologies**: Tests must be able to fail
- **Gate**: `./tasks.sh test` before any commit

---

## Settings

- **Repository**: `/home/kris/00___Castle/07__WorkShops/hypergraph`
- **Working Dir**: `/home/kris/00___Castle/07__WorkShops/hypergraph`
- **Python**: 3.13.5
- **Test Command**: `./tasks.sh test`
