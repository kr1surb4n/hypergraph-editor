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

## Current Active Plan


## Existing Work Logs
*(Populated as work progresses)*

---

## Global Settings
- **Repository**: TO_BE_DECIDED
- **Working Dir**: `/home/kris/00___Castle/07__WorkShops/hypergraph`
- **Test Command**: `make test` (must pass 38/38)