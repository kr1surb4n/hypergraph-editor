# AGENTS.md — Global Agent Instructions

## Mandatory Logging and Tracking Policy

**Every response, every task, every piece of work MUST be logged and tracked.**

### 1. Log Structure
Each task gets its own Markdown file in `work_logs/` with:
- **Task ID** and **Title**
- **User prompt** that initiated it
- **What was done** (step by step)
- **Why** (reasoning, references to specs/plans)
- **Errors encountered** and **how solved**
- **Commands run** with output
- **Files created/modified**
- **Verification steps** and results
- **Next steps** or blockers

### 2. State Synchronization (The "Truth" Loop)
To prevent drift between action and planning, the agent must synchronize the following files **after every logical change or task completion**:

- **`PROJECT_STATE.md`**: Update the high-level progress (checkboxes, phase status).
- **`NEXT_STEPS.md`**: Update the active queue (mark completed, add new immediate tasks).
- **`work_logs/`**: Append the final results of the task.

**No task is considered complete until the log exists AND the state files are synchronized.**

### Log Naming
`work_logs/YYYY-MM-DD_HH-MM_task-slug.md`

### Required Content per Log Entry
```markdown
# Task: <title>

## User Prompt
> <exact user message>

## Plan Reference
- <link to spec/plan item>

## Actions Taken
1. <step 1> — <command/file>
2. <step 2> — <command/file>
...

## Errors & Solutions
| Error | Solution |
|-------|----------|
| ... | ... |

## Verification
- <test/command> — <result>

## Files Touched
- <file> — <what changed>

## Next Steps
- ...
```

### Enforcement
- **No task is complete** until its log file exists, state files are updated, and it is committed.
- **Every git commit** must reference the log file.
- **Agent must append** to log in real-time during work.

### File Handling Rules
- **Never delete Markdown (.md) files** you created or are using during work. If you no longer need a file you created, leave it — do not remove it. If you are unsure whether a file is still needed, leave it untouched.
- **Never delete any existing .md file** in the project, including analysis/*, guides/*, docs/*, root *.md files. If a file exists in the repository, preserve it.
- **Create instead of delete**: if a topic needs coverage, add a new file; do not remove an existing one to replace it.


---

## Way of Working (agreed 2026-10-30)

**Top-down, small steps, small models.**

1. **Start at the highest abstraction.** Before any UI or code, write the smallest
   model that expresses the idea, and a test that states the requirement in the
   plainest possible way. If the model can't pass the test, the idea is not clear yet.
2. **One requirement per iteration.** Take the next requirement, write the failing
   test, make it pass, then go down one level. No batch rewrites, no "while I'm here".
3. **The editor is the first consumer of the library.** The library's interface is
   *extracted* from the calls the canvas actually makes — never designed in the
   abstract first. If a method has no UI action behind it, it doesn't ship yet.
4. **The model is the contract.** The project document model (project → pane →
   element → relation → group) lives in its own small, dependency-free module.
   The canvas, the library and the future storage layer are all clients of it.
5. **Nothing from a chat snippet goes in unrun.** Prototype code is reference, not
   source. Rewrite it and prove it with a test.
6. **Each iteration ends with:** tests green, work log appended,
   `PROJECT_STATE.md` and `NEXT_STEPS.md` updated, one conventional commit that
   names the log file.

### Smallest possible code

Every function starts as the smallest thing that expresses one idea. This is the
seed of the model — one element, in one function:

```python
import os, uuid

# Make one element for a path: the id names it, a few dimensions describe it.
def make_element(path: str, canvas_id: str) -> dict:
    # Untouched entries get a deterministic id, so two processes agree without saving.
    element_id = str(uuid.uuid5(uuid.UUID(canvas_id), path))
    # The kind is the only thing the renderer needs from the world.
    kind = "folder" if os.path.isdir(path) else "file"
    return {
        "id": element_id,
        "uri": path,
        "kind": kind,
        "presentation": {"x": 0.0, "y": 0.0, "w": 180.0, "h": 60.0},
        "hidden": False,
    }
```

What the example is meant to show: one plain line above the function, one plain
line above each non-obvious step, a flat record you could read in a diff, and no
cleverness. Later versions add dimensions; they do not add depth. The same two
inputs must always give the same id, because that is what lets two processes merge.

### Progress states
- **Model** — dataclasses + tests, no UI. Must pass before the next layer starts.
- **Canvas** — infinite canvas with nodes, notes, arrows, boxes, autosave.
- **Store** — `.canvas/` sidecars, then conflict-free merges across processes.
- **Graph** — relations are elements, N-ary from the start; HIF in and out.
- **Perspectives** — per-element forms, pane forms, box environments.
- **Materialization** — a virtual place becomes a real folder.

---

## Current Active Plan

No plan yet. The design doc will live in `docs/superpowers/specs/` once approved.

## Existing Work Logs

- `work_logs/2026-10-30_10-40_project-analysis-and-questions.md`

---

## Global Settings
- **Repository**: `/home/kris/00___Castle/07__WorkShops/hypergraph`
- **Working Dir**: `/home/kris/00___Castle/07__WorkShops/hypergraph`
- **Python**: 3.13.5
- **Test Command**: `./tasks.sh test`

---

## Testing discipline

- Two tiers: `hypergraph-easy-library/tests/unit/` is strongly isolated (`tmp_path`, no shared state); `hypergraph-easy-library/tests/acceptance/` is weak isolation on purpose — one session copy of the committed fixture.
- Acceptance tests are ordered and must run whole (`./tasks.sh test-acceptance`); a single scenario run alone may fail by design.
- Every test names its requirement `R#` in a comment, drawn from `docs/superpowers/specs/2026-11-02-test-requirements.md`.
- No tautologies: no test that asserts imports, constants, or its own arithmetic; a test must be able to fail.
- UI behaviour lives in `editor/actions.py` and is tested without a display; a test that needs a real window belongs in `MANUAL_TESTS.md`.
- `./tasks.sh test` is the gate before any commit.
