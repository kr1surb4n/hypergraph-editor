# Work Log — Task: Group-box multi-select root cause (2026-11_08)

Follow-up to the dispatched code review (findings fixed: container refresh bug +
docs sync, commits `cb4800c`, `9c90ea4`) and the user report: "No ability to create
group boxes."

## What was asked

User: "No ability to create group boxes." Dispatched under systematic-debugging.

## Root cause (Phase 1 → hypothesis confirmed by source)

- Group-box creation requires ≥2 selected members; `_on_add_box` silently no-ops
  below that.
- DearPyGui node-editor multi-select uses the ImNodes `MultipleSelectModifier`
  (= Ctrl+Click, Cmd+Click on macOS) — confirmed in imnodes source and DPG docs.
- The repo's instructions told users to shift-click for multi-select, so a
  shift-click selection never accumulated two nodes and group creation silently
  did nothing.

## Fix

- MANUAL_TESTS.md: "select both nodes (shift-click)" → "(ctrl-click, or cmd-click on macOS)".
- IMPLEMENTATION_PLAN.md: same correction.
- Design spec §7.1: noted that group creation uses the multi-selection
  (Ctrl+Click / Cmd+Click) and that <2 members is not a group.

## Verification

- `./tasks.sh test` → **122 passed** (fresh run before commit).

## Commits

- `06fa301` docs: correct group-box multi-select instructions to ctrl/cmd-click
