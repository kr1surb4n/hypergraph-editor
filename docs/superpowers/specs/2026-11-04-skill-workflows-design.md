# Skill Workflows Design

**Date:** 2026-11-04  
**Status:** Draft  
**Reference:** `AGENTS.md` Skills Invocation section

---

## Overview

This document specifies the 17 superpowers skills and their workflows for the hypergraph project.

---

## Skill Definitions

### 1. `using-superpowers` (Entry Point)

**Purpose:** Establish how to find and use skills; required first in every conversation.

**Workflow:**
1. Invoke immediately on any task start
2. Lists all available skills
3. User reads and understands skill priorities
4. Invoke appropriate skill for task type

**When:** Always first

---

### 2. `brainstorming` (Creative Work)

**Purpose:** Clarify requirements before building.

**Workflow:**
1. Invoke after `using-superpowers`
2. Gather requirements through questions
3. Lay out approaches (2-3 options)
4. User selects approach
5. Write design doc → `docs/superpowers/specs/YYYY-MM-DD-topic-design.md`
6. Invoke `writing-plans`

**When:** Building features, planning, design work

---

### 3. `systematic-debugging` (Bug Investigation)

**Purpose:** Structured bug investigation.

**Workflow:**
1. Invoke after `using-superpowers`
2. Reproduce bug
3. Isolate cause
4. If tests needed → invoke `test-driven-development`
5. Fix code
6. Verify → `verification-before-completion`

**When:** Any bug, test failure, unexpected behavior

---

### 4. `test-driven-development` (Implementation)

**Purpose:** Write test before implementation.

**Workflow:**
1. Invoke for feature/bugfix
2. Write failing test
3. Write code to pass test
4. Refactor if needed
5. Verify → `verification-before-completion`

**When:** Any implementation task

---

### 5. `writing-plans` (Multi-step Tasks)

**Purpose:** Break spec/requirements into steps.

**Workflow:**
1. Invoke with spec/requirements
2. Create plan document: `docs/superpowers/plans/YYYY-MM-DD-plan.md`
3. List steps with dependencies
4. Invoke `executing-plans` or `subagent-driven-development`

**When:** Multi-step tasks with existing spec

---

### 6. `executing-plans` (Inline Implementation)

**Purpose:** Implement approved plan in current session.

**Workflow:**
1. Invoke with plan reference
2. Execute steps one by one
3. Update log after each step
4. Verify after each step
5. Final verification → `verification-before-completion`

**When:** Current session, inline execution

---

### 7. `subagent-driven-development` (Parallel Tasks)

**Purpose:** Independent tasks with separate agents.

**Workflow:**
1. Invoke with task list
2. Dispatch subagent per task
3. Each agent works independently
4. All verify → `verification-before-completion`
5. Merge results

**When:** 2+ independent tasks without shared state

---

### 8. `dispatching-parallel-agents` (Agent Scheduling)

**Purpose:** Split work across multiple agents.

**Workflow:**
1. Invoke with task descriptions
2. Assign tasks to agents
3. Agents work in parallel
4. All verify → `verification-before-completion`
5. Merge results

**When:** 2+ independent tasks

---

### 9. `verification-before-completion` (Evidence First)

**Purpose:** Verify before claiming done.

**Workflow:**
1. Run verification commands
2. Confirm output passes
3. Save to work log
4. Update state files
5. Commit

**When:** About to commit/PR

---

### 10. `requesting-code-review` (Review Ready)

**Purpose:** Ready for review.

**Workflow:**
1. Task complete
2. Update work log
3. Update state files
4. Request review

**When:** Task complete, major feature done

---

### 11. `receiving-code-review` (Implementing Feedback)

**Purpose:** Implement review feedback.

**Workflow:**
1. Receive feedback
2. Prioritize suggestions
3. Implement changes → `executing-plans`
4. Verify → `verification-before-completion`

**When:** Review feedback received

---

### 12. `report` (Issue Creation)

**Purpose:** Create GitHub issue/bug report.

**Workflow:**
1. Invoke with issue details
2. Collect diagnostics
3. Add reproduction context
4. Publish via GitHub CLI

**When:** User wants to report OpenCode issue

---

### 13. `opencode` (Platform Questions)

**Purpose:** Questions about OpenCode itself.

**Workflow:**
1. Invoke with question
2. Answer based on documentation
3. If unknown → research or escalate

**When:** How OpenCode works, configuring, troubleshooting

---

### 14. `diagnosing-superpowers` (Session Issues)

**Purpose:** Session went wrong.

**Workflow:**
1. Invoke after `using-superpowers`
2. Identify cause (skill didn't fire? context missing?)
3. If bug → invoke `report`
4. Restart with corrected approach

**When:** Repeated work, ignored plans, stumbles

---

### 15. `writing-skills` (Skill Management)

**Purpose:** Create/edit/verify skills.

**Workflow:**
1. Identify skill to create/modify
2. Write skill content
3. Test skill workflow
4. Verify with user

**When:** New skill or modifying existing

---

### 16. `finishing-a-development-branch` (Integration)

**Purpose:** Integration decision.

**Workflow:**
1. Implementation complete
2. All tests pass
3. Decide: merge, branch, or discard
4. Document decision

**When:** Implementation done, tests pass

---

### 17. Platform Reference Files

**Purpose:** Platform-specific tool adaptations.

**Files:**
- `references/claude-code-tools.md`
- `references/codex-tools.md`
- `references/pi-tools.md`
- `references/antigravity-tools.md`
- `references/hermes-tools.md`
- `references/muse-tools.md`

**When:** Platform adaptation needed

---

## Skill Priority Table

| Task Type | Skills to Invoke |
|-----------|------------------|
| Building new feature | `using-superpowers` → `brainstorming` → design doc → `writing-plans` → `executing-plans` |
| Fixing a bug | `using-superpowers` → `systematic-debugging` → (`test-driven-development` if needed) → `verification-before-completion` |
| Parallel tasks | `using-superpowers` → `dispatching-parallel-agents` |
| Review cycle | `requesting-code-review` (task complete) / `receiving-code-review` (implementing feedback) |
| Session went wrong | `using-superpowers` → `diagnosing-superpowers` → (`report` if bug) |
| Ready to commit | `verification-before-completion` |

---

## Red Flags

These thoughts mean STOP—you're rationalizing:

| Thought | Reality |
|---------|---------|
| "This is just a simple question" | Questions are tasks. Check for skills. |
| "I need more context first" | Skill check comes BEFORE clarifying questions. |
| "Let me explore the codebase first" | Skills tell you HOW to explore. Check first. |
| "I can check git/files quickly" | Files lack conversation context. Check for skills. |
| "I'll just do this one thing first" | Check BEFORE doing anything. |

---

## Usage Scenarios

### Scenario A: Building a New Feature

```
1. Invoke `using-superpowers` (required first)
2. Invoke `brainstorming` (clarify requirements)
3. Write design doc → `docs/superpowers/specs/2026-11-04-feature-design.md`
4. Invoke `writing-plans` (break into steps)
5. For each step:
   - If simple → `executing-plans`
   - If parallel tasks → `subagent-driven-development`
   - If complex → `test-driven-development` first
6. Before commit → `verification-before-completion`
7. After merge → `requesting-code-review` (for next task)
```

### Scenario B: Fixing a Bug

```
1. Invoke `using-superpowers`
2. Invoke `systematic-debugging` (structured investigation)
3. If needs tests → `test-driven-development`
4. Fix code
5. Verify → `verification-before-completion`
6. Commit with log reference
```

### Scenario C: Session Went Wrong

```
1. Invoke `using-superpowers`
2. Invoke `diagnosing-superpowers`
3. Identify cause (skill didn't fire? context missing?)
4. If bug → `report` (create GitHub issue)
5. Restart with corrected approach
```

### Scenario D: Review Cycle

```
1. Task complete → `requesting-code-review`
2. Review feedback received → `receiving-code-review`
3. Implement changes → `executing-plans`
4. Verify → `verification-before-completion`
5. Merge
```

### Scenario E: Multi-Task Sprint

```
1. Identify 2+ independent tasks
2. Invoke `dispatching-parallel-agents`
3. Each agent works independently
4. All verify → `verification-before-completion`
5. Merge in parallel
```

---

## Design Decisions

### Why This Structure?

1. **Skills-first:** `using-superpowers` always first establishes context
2. **Task-type mapping:** Clear 1:1 mapping between task type and skills
3. **Progressive depth:** Simple tasks → single skill; complex → skill chain
4. **Verification emphasis:** `verification-before-completion` before every commit
5. **Documentation:** All workflows documented in `docs/superpowers/specs/`

### Trade-offs

- **Pros:** Clear workflow, minimal rationalization, audit trail via logs
- **Cons:** Slightly more overhead, requires discipline to invoke correctly

---

## References

- `AGENTS.md` — Skills invocation summary
- `~/.config/opencode/agents/global-rules.md` — Global rules
- `docs/superpowers-analysis.md` — Analysis of current AGENTS.md
- `docs/superpowers-analysis.md` — Token reduction analysis

---

**Status:** Draft  
**Next:** User review, implementation testing
