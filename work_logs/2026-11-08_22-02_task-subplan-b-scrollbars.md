# Work Log — 2026-11-08 — Sub-plan B follow-up: user requirement to stop following + add scroll bars

## Task
User pushback: "there are still the same issues. analyze the code step by step and tell me how it works. do not fix anything. check documentation of dearpygui" -> investigation -> "yes do. investigate the problem" -> user decision: "i don't want the container window to follow !!! this whole time. it has stay in place."

## Change this round
- User requirement: container window must NOT follow pan; add scroll bars.
- Fix: _on_canvas_scroll no longer re-anchors open container windows; _on_mouse_wheel delegates.
- Tests rewritten for new contract: pan must leave window in place -> RED -> GREEN.
- Added scroll bars: horizontal_scrollbar=True on container window and editor child window (canvas).
- Updated stale comments.

## Verification
- ./tasks.sh test -> 146 passed.

## Next
- Sub-plan C: entity owns canvas coordinates (canonical state move).
