# NEXT_STEPS.md — Active Queue

Only the immediate work. Completed items move to `PROJECT_STATE.md`.

## Completed — Tab Architecture & API Fix (2026-11-04 to 2026-11-05)

- ✅ Tab bar positioned below toolbar
- ✅ Root tab (non-closable) always present
- ✅ Open boxes create new tabs with their own canvas state
- ✅ Tab switching works
- ✅ Tab closing saves state and switches to another tab
- ✅ All canvas handlers updated to use active tab state
- ✅ Tab close callback API fix: removed non-existent `set_tab_close_callback()` API call; tab closing now handled natively via dearpygui's `closable` flag

## Now — Tab Verification

User needs to verify:
1. **Root tab** — present, non-closable
2. **Opening a box** — creates new tab with its own editor
3. **Tab switching** — works correctly
4. **Closing a tab** — saves state, switches to another tab
5. **Box double-click** — opens in new tab, closes in current tab

## Immediate Next Tasks

After user verification:
1. **Grouping nodes** — select nodes in current tab, group into box, box opens in new tab
2. **Child windows** — boxes are already new tabs; now need to implement child_window inside tab for nested box containment
3. **Zoom** — implement zoom controls
4. **Container approach** — DPG node_editor cannot nest, so tabs are the correct architecture

## Superpowers Optimization (Analysis Complete 2026-11-04)

- [x] Analysis document: `docs/superpowers-analysis.md`
- [x] User approval received for AGENTS.md modifications
- [x] Phase 2: Remove duplication (global-rules, git discipline, answers section)
- [x] Phase 3: Add superpowers core (skills invocation, priority, red flags)
- [x] Phase 4: Add platform references
- [x] Phase 5: Test and verify token reduction — 79 tests passed

## Blocked
- (none - tab architecture is complete)
