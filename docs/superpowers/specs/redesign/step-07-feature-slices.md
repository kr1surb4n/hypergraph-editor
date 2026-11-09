# Step 7 — Feature Migration Slices

**Goal:** deliver user-visible capability in small, verifiable increments after the foundation.

## 7.1 Slice planning rules

### Instructions
1. Each slice must name:
   - user value,
   - commands/policies involved,
   - representations/views involved,
   - persistence impact,
   - tests/verification,
   - rollback/fallback.
2. Do not bundle unrelated slices.
3. Keep old and new paths selectable/coexisting until the slice is proven.

### Verification
- A slice can be reviewed and tested independently.

## 7.2 Slice A — Infinite canvas shell + basic objects

### Instructions
1. Implement/enable (in later coding phase): pan/zoom canvas, create/select/move/delete basic local objects, right-click menu skeleton.
2. Route all mutations through commands.
3. Verify no `node_editor` dependency in the new path.

### Verification
- Basic spatial editing works and is undoable.

## 7.3 Slice B — Extensible representations (file/filesystem-first)

### Instructions
1. Deliver registry + “Represent as…” focused first on files/filesystem: fallback/card, path/filename, file contents/text preview, image display, properties/attributes, virtual note.
2. Prove representation-specific actions and per-placement representation choice (including safe, gated file actions later).
3. Add extension registration tests/contracts.

### Verification
- A new representation can be added by registration + module, not core edits.
- Core file inspection/display needs work without requiring rich non-file editors.

## 7.4 Slice C — References/proxies across canvases

### Instructions
1. Deliver “use element from portal/other canvas on main canvas” as live reference/proxy.
2. Implement local presentation/representation with linked read-only data by default.
3. Implement explicit enable read-write and make-real-copy flows.
4. Handle broken references safely.

### Verification
- The overlay model from Step 4 works for the main agreed cases.

## 7.5 Slice D — Portals and navigation

### Instructions
1. Deliver enter/navigate (default main/start behavior) with back/breadcrumb support.
2. Deliver open in place portal/virtual-canvas.
3. Apply nested/cycle safeguards.

### Verification
- Users can both focus (enter) and compare (portal) without losing context/state.

## 7.6 Slice E — Named relations (software organization)

### Instructions
1. Deliver relation data contracts/commands first (create/remove/query/follow), independent of visualization.
2. Add simple inspection/follow UI (lists, properties, navigation), not mandatory graph edges.
3. Optionally add a graph/link representation later as a pluggable view.
4. **Carry-over decision:** old/current behavior considered loading relations from ancestor canvases up to a plateau. During this slice/migration, explicitly decide whether to keep that behavior, simplify it, or replace it with explicit relation sources/scopes. Document the decision; do not inherit it accidentally.

### Verification
- Relations are useful for software work without forcing a complex default UI.
- Ancestor/plateau relation-source behavior is explicitly decided.

## 7.7 Slice F — File-explorer operations (explicitly gated)

### Instructions
1. Define/implement move/copy/link operations through representation actions and explicit commands.
2. Separate filesystem effects from workspace metadata effects.
3. Require explicit enablement and an **unpleasant keyboard+mouse combination** (exact gesture finalized in UI design) plus clear confirmation/policy for destructive/real filesystem mutations.
4. Audit/log filesystem commands distinctly from view-local commands.

### Verification
- Nautilus/Nemo-like intentions (move/copy/link) map clearly and safely.
- Accidental filesystem mutation is difficult.

## 7.8 Checklist — Step 7 complete

- [ ] Slice rules adopted.
- [ ] Slice A–F scoped with value/commands/views/persistence/verification.
- [ ] Dependencies between slices identified.
- [ ] Legacy coexistence/fallback noted per slice.
