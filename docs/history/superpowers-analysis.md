# Superpowers Skills Analysis

**Date:** 2026-11-04  
**Goal:** Reduce token usage by aligning AGENTS.md with superpowers skills

---

## 1. What Superpowers Skills Exist

### Core Skills (17 total)

| Skill | Purpose | When to Use |
|-------|---------|-------------|
| `using-superpowers` | Entry point, establishes how to find/use skills | First thing in any conversation |
| `brainstorming` | Pre-creative-work: gather requirements, clarify intent | Before building features, planning, design |
| `systematic-debugging` | Structured bug investigation | Any bug, test failure, unexpected behavior |
| `test-driven-development` | Write test before implementation | Any feature/bugfix implementation |
| `writing-plans` | Multi-step task planning | Have spec/requirements for complex task |
| `executing-plans` | Implement an approved plan | Current session, inline execution |
| `subagent-driven-development` | Independent parallel tasks | Multiple tasks without shared state |
| `dispatching-parallel-agents` | Split work across agents | 2+ independent tasks |
| `verification-before-completion` | Evidence before claiming done | About to commit/PR, verify first |
| `requesting-code-review` | Ready for review | Task complete, major feature done |
| `receiving-code-review` | Implementing review feedback | Before implementing suggestions |
| `report` | Create GitHub issue/bug report | User wants to report OpenCode issue |
| `opencode` | Questions about OpenCode itself | How it works, configuring, troubleshooting |
| `diagnosing-superpowers` | Session went wrong | Repeated work, ignored plans, stumbles |
| `writing-skills` | Create/edit/verify skills | New skill or modifying existing |
| `finishing-a-development-branch` | Integration decision | Implementation done, tests pass |

### Platform Reference Files (6)

- `references/claude-code-tools.md`
- `references/codex-tools.md`
- `references/pi-tools.md`
- `references/antigravity-tools.md`
- `references/hermes-tools.md`
- `references/muse-tools.md`

---

## 2. What's in Current AGENTS.md

### Mandatory Logging Policy ✓
- Work log structure (`work_logs/YYYY-MM-DD_HH-MM_task-slug.md`)
- State synchronization (`PROJECT_STATE.md`, `NEXT_STEPS.md`)
- Log naming convention
- Required content template
- File handling rules

### Way of Working ✓
- Top-down approach
- One requirement per iteration
- Model as contract
- Smallest possible code
- Progress states (6 phases)

### Global Settings ✓
- Repository path
- Working directory
- Python version
- Test command

### Testing Discipline ✓
- Unit vs acceptance isolation
- Test naming requirements
- Tautology rules
- UI behavior testing

### What's Missing
- **Skills invocation rule** (the core superpowers mechanic)
- **Skill priority guidance** (when multiple apply)
- **Red flags table** (rationalization traps)
- **Skill workflow descriptions** (how each skill works)
- **Platform adaptation notes** (reference files)

---

## 3. What Should Be Left in AGENTS.md

### Keep (Current Content)
1. **Logging & Tracking** - Essential for auditability, works independently
2. **Way of Working** - Project-specific methodology (top-down, small steps)
3. **Progress States** - Hypergraph-specific phases (Model → Canvas → Store → Graph → Perspectives → Materialization)
4. **Global Settings** - Environment context
5. **Testing Discipline** - Test structure specific to this project

### Remove or Move
1. **"Global Rules" duplication** - The AgentVault `global-rules.md` already covers:
   - Comments in code
   - Git repository discipline
   - Answers and reports

   *These are general best practices, not hypergraph-specific.*

---

## 4. Token Reduction Strategies

### High Impact (>50 tokens saved)

| Current | Change | Savings |
|---------|--------|---------|
| `global-rules.md` section (39 lines) | Remove entirely | ~500 chars |
| Redundant "Always work in git" rule | Reference AgentVault instead | ~100 chars |
| Long "Mandatory Logging" prose | Replace with skill references | ~200 chars |
| "Way of Working" intro | Compress to checklist | ~100 chars |

### Medium Impact (20-50 tokens)

| Current | Change | Savings |
|---------|--------|---------|
| Log structure detail | Point to logging skill | ~80 chars |
| State sync explanation | Reference verification skill | ~60 chars |
| "No task is complete" enforcement | Move to skill workflow | ~50 chars |
| File handling rules | Consolidate to one rule | ~40 chars |

### Low Impact (<20 tokens)

| Current | Change | Savings |
|---------|--------|---------|
| Date annotations | Remove or inline | ~20 chars |
| Code example | Reduce to pseudo | ~50 chars |
| Redundant bold text | Flatten hierarchy | ~30 chars |

---

## 5. Usage Scenarios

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
1. Invoke `diagnosing-superpowers`
2. Identify cause (skill didn't fire? context missing?)
3. If bug → `report` (create GitHub issue)
4. Restart with corrected approach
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

## 6. Modification Plan

### Phase 1: Backup & Document (Current)
- [x] Backup AGENTS.md to `docs/`
- [ ] Create this analysis document
- [ ] Document all skills

### Phase 2: Remove Duplication
- [ ] Delete `global-rules.md` section (refer to AgentVault instead)
- [ ] Remove git discipline rules (already in global-rules.md)
- [ ] Remove answers/reports section (already in global-rules.md)

### Phase 3: Add Superpowers Core
- [ ] Add "Skills Invocation" section (mandatory `using-superpowers`)
- [ ] Add "Skill Priority" guidance
- [ ] Add "Red Flags" table
- [ ] Add brief descriptions of when to invoke each skill

### Phase 4: Add Platform References
- [ ] Add note about platform-specific reference files
- [ ] List available reference files

### Phase 5: Test & Refine
- [ ] Run `./tasks.sh test` to ensure no breakage
- [ ] Verify log flow still works
- [ ] Check token count reduction

---

## 7. Proposed New AGENTS.md Structure

```
# AGENTS.md — Global Agent Instructions

## Skills Invocation (REQUIRED FIRST)
- Every task starts with `using-superpowers`
- Then invoke appropriate skill:
  - Building → `brainstorming` → design doc → `writing-plans` → `executing-plans`
  - Bug → `systematic-debugging` → `test-driven-development`
  - Parallel → `dispatching-parallel-agents`
  - Review → `requesting-code-review` / `receiving-code-review`
  - Done → `verification-before-completion`
  - Wrong → `diagnosing-superpowers`
- See `docs/superpowers/specs/` for detailed skill workflows

## Project-Specific Workflow
### Way of Working
- Top-down, small steps, small models
- One requirement per iteration
- Model as contract (project → pane → element → relation → group)
- Nothing from chat snippets goes in unrun

### Progress States
- Model → Canvas → Store → Graph → Perspectives → Materialization

## Logging (Refer to AgentVault)
- Work logs in `work_logs/`
- State sync: `PROJECT_STATE.md`, `NEXT_STEPS.md`
- See `~/.config/opencode/agents/global-rules.md` for full policy

## Testing
- Unit tests: strongly isolated (`tmp_path`)
- Acceptance tests: ordered, run whole
- Tests name requirements: `R#` from `docs/superpowers/specs/2026-11-02-test-requirements.md`
- Gate: `./tasks.sh test` before commit

## Settings
- Repository: `/home/kris/00___Castle/07__WorkShops/hypergraph`
- Working Dir: `/home/kris/00___Castle/07__WorkShops/hypergraph`
- Python: 3.13.5
- Test Command: `./tasks.sh test`
```

---

## 8. Token Savings Estimate

| Section | Current Lines | Proposed Lines | Savings |
|---------|---------------|----------------|---------|
| Global Rules (full) | 39 | 0 (referenced) | 39 |
| Logging detail | 60 | 3 | 57 |
| Way of Working intro | 19 | 5 | 14 |
| Progress states | 7 | 1 | 6 |
| Current Active Plan | 3 | 1 | 2 |
| Existing Work Logs | 3 | 1 | 2 |
| **Total** | **122** | **~24** | **~98 lines** |

**Estimated tokens saved:** ~700-900 tokens (50-60% reduction)

---

## 9. Next Steps

1. User approval: confirm proposed changes
2. Create new AGENTS.md with reduced content
3. Create design doc: `docs/superpowers/specs/2026-11-04-skill-workflows-design.md`
4. Test with a sample task using new workflow
5. Verify token reduction

---

**Analysis complete. Awaiting user approval for modifications.**
