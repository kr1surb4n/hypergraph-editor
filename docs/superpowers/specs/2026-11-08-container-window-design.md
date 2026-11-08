# Container Window Design — 2026-11-08

Small change: the container view becomes a real floating window that IS the box's
current representation. Approved as approach A by the user in this session ("go").

## Intent and why

Today `Open Container` builds a `dpg.child_window` nested inside the main window.
A child_window has no title bar and cannot be moved, resized or closed by the
user — its position is set programmatically only. The user experiences the
container as locked. The editor's core rule is that a single element can carry
several representations (node, tab, container window are views of one element —
nothing is copied, the element is the identity). So the container view switches
representation: while the window is open the box **is** the window; it does not
stay on the canvas as a second copy.

## Goals

- The container window floats: movable, resizable, closable (title bar + X).
- The window carries the box's identity: the open-box label ("▼ box: sub (180×60)")
  and the open-box border style.
- While a container window is open, the owning canvas does not draw the box node
  (it went away; it comes back when the window closes).
- The window remembers its position: moving it writes the new position back into
  the box's presentation and persists it; reopening lands where it was left.
- Double-click on the window frame (not over a hosted element) closes it back
  into a box node; right-click on the frame offers the element menu with
  "Close Container".
- The child canvas renders inside exactly as today (notes stay editable).

## Non-goals

- No model/schema change: `box["representation"]`, presentation and sidecar
  save/load already carry everything; "shown as container window" stays GUI
  state (`_CONTAINER_VIEWS`) — per the decided "representation is view state".
- No clip/drag/size sync from window resize into the box (only position).
- Inline containers, portals, panes (M3/M4) stay out.

## Approaches considered

- **A. View-layer switch (chosen).** Floating window + render filter on the
  owning canvas. Nothing in the model fights one element having several views;
  a crash only resets the view (box shows as a node again). Cheap and honest.
- **B. Model-level representation state** (persisted per pane/canvas). Cleaner
  for future multi-pane/portal work but heavier; deferred to M3/M4.

## Decided in conversation

- When the window is open the box vanishes from the parent canvas entirely
  (no ghost), and its position is remembered across close/reopen (user).
- The window gets the box's label, borders, double-click and context menu (user).

## Builder's calls

- The X button and guiding reconcile treat an "X-closed" window exactly like a
  double-click close: destroy state, mark the box closed, persist.
- A box with an open container view shows a one-item element menu: "Close Container"
  (Open in Tab/Open Container stay for closed boxes).
- Window position maps 1:1 to the box's presentation position (title-bar offset
  is accepted; the box and window stay visually consistent because both sides
  derive from the same stored position).
