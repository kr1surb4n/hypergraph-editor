# Work Log — 2026-11-08 — Sub-plan B follow-up: user opts out of pan-follow

## Task
User pushback: "there are still the same issues. analyze the code step by step and tell me how it works. do not fix anything. check documentation of dearpygui" -> investigation -> "yes do. investigate the problem" -> new round findings -> user decision: "i don't want the container window to follow !!! this whole time. it has stay in place."

## Investigation
- Round 1: binding missing -> fixed (e0e96d2).
- Round 2: wheel handler missing -> added (330feeb).
- Round 3: user reverses requirement: container window must NOT follow pan; it should stay in place.

## TDD
- Rewrote pan tests to the new contract: a pan must leave the open container window in place.
- RED: both rewritten tests failed (window moved 230 != 130).
- Fix: _on_canvas_scroll no longer re-anchors open container windows (stays in place);
  _on_mouse_wheel delegates to it.

## Verification
- ./tasks.sh test -> 146 passed.

## Next
- Sub-plan C: entity owns canvas coordinates (canonical state move).
